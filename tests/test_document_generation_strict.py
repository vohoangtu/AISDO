import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.agents import PMAgent, ArchitectAgent, PlannerAgent
from app.orchestrator import orchestrator
from app.reviewer import auto_reviewer


TUZY = '''Tuzy Studio bán dịch vụ thiết kế website, hosting, tên miền.
- Trang chủ
- Liên hệ: form, chi nhánh, fanpage, bản đồ
- Về chúng tôi
- Sản phẩm: danh mục 3 cấp
- Tin tức
- Tuyển dụng
- Gallery'''


class StrictDocumentTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_canned_documents_on_ai_failure(self):
        pm, architect, planner = PMAgent(), ArchitectAgent(), PlannerAgent()
        calls = [
            (pm, lambda: pm.generate_intake_dossier('Tuzy', TUZY, 'enterprise', True, '/tmp/tuzy')),
            (architect, lambda: architect.generate_section({}, 'Tuzy', 'PRD')),
            (architect, lambda: architect.generate_single_section({'title': '1. Kiến trúc', 'prompt': ''}, 'Tuzy', 'PRD')),
            (planner, lambda: planner.draft_tasks('PRD', 'Architecture', 'Tuzy')),
            (planner, lambda: planner.revise_tasks('old', [], [])),
        ]
        for agent, call in calls:
            with self.subTest(agent=agent.name):
                with patch.object(agent, 'execute_task', AsyncMock(return_value='')):
                    with self.assertRaises(ValueError):
                        await call()
        with self.assertRaises(ValueError):
            planner.extract_structured_tasks('', 'Tuzy', TUZY)

    async def test_intake_keeps_storefront_scope_and_requests_analysis(self):
        pm = PMAgent()
        with patch.object(pm, 'execute_task', AsyncMock(return_value='Phân tích ' * 60)) as call:
            await pm.generate_intake_dossier('Tuzy', TUZY, 'enterprise', True, '/tmp/tuzy')
        prompt = call.call_args.args[0]
        self.assertIn(TUZY, prompt)
        self.assertIn('Không tự chọn công nghệ', prompt)
        self.assertIn('không chỉ chép lại input', prompt)

    async def test_review_does_not_invent_score(self):
        with patch('app.reviewer.llm_client.chat_completion', AsyncMock(return_value='')):
            with self.assertRaises(ValueError):
                await auto_reviewer.review_artifact(1, 'Có bảng | ' * 100)

    async def test_missing_requirement_blocks_high_score(self):
        response = {'overall_score': 9.8, 'requirements_coverage': [
            {'input_id': 'INPUT-001', 'status': 'missing', 'evidence': ''}],
            'unsupported_requirements': []}
        with patch('app.reviewer.llm_client.chat_completion', AsyncMock(return_value=json.dumps(response))):
            review = await auto_reviewer.review_artifact(1, 'Storefront', original_requirements='Danh mục 3 cấp')
        self.assertEqual(review['verdict'], 'NEEDS_REVISION')
        self.assertLess(review['overall_score'], 8)

    async def test_review_requires_complete_coverage_and_real_evidence(self):
        for coverage in ([], [{'input_id': 'INPUT-001', 'status': 'covered', 'evidence': 'invented'}]):
            response = {'overall_score': 9.8, 'requirements_coverage': coverage, 'unsupported_requirements': []}
            with patch('app.reviewer.llm_client.chat_completion', AsyncMock(return_value=json.dumps(response))):
                if not coverage:
                    with self.assertRaises(ValueError):
                        await auto_reviewer.review_artifact(1, 'Storefront', original_requirements='Gallery')
                else:
                    review = await auto_reviewer.review_artifact(1, 'Storefront', original_requirements='Gallery')
                    self.assertEqual(review['verdict'], 'NEEDS_REVISION')

    def test_new_project_has_no_documents_tasks_or_fake_approval(self):
        storage = MagicMock()
        storage.get_project.side_effect = lambda _: storage.save_project.call_args.args[0]
        runner = MagicMock()
        runner.init_workspace.return_value = {'workspace_path': '/tmp/tuzy'}
        with patch('app.orchestrator.project_storage', storage), patch('app.orchestrator.real_runner', runner):
            project = orchestrator._create_project_with_id(
                'tuzy', 'Tuzy', TUZY, 'enterprise', True, '', False,
                'php-laravel13', '1k', '', True, 'Owner')
        self.assertEqual(project['workflow']['current_stage'], 2)
        self.assertEqual(len(project['input_requirements']), 8)
        self.assertGreater(len(project['stages']['1']['content']), 300)
        self.assertFalse(project['stages']['1']['needs_execution'])
        self.assertTrue(project['stages']['2']['needs_execution'])
        for stage in project['stages'].values():
            self.assertEqual(stage['review']['verdict'], 'PENDING')
            self.assertEqual(stage['review']['overall_score'], 0)
        storage.save_wbs_tasks.assert_called()
        self.assertGreaterEqual(len(project['subsystems']), 3)
