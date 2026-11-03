import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from app.agents import ArchitectAgent
from app.intake_service import apply_po_clarifications_to_markdown, reexecute_intake
from app.orchestrator import orchestrator, GateAuthenticationError
from app.reviewer import auto_reviewer
from app.storage import ProjectStorage


class Stage123ReviewTests(unittest.IsolatedAsyncioTestCase):
    def project(self, answer='Confirmed'):
        return {
            'id': 'review-test', 'name': 'Test', 'idea': 'Search products',
            'workflow': {'current_stage': 4, 'status': 'RUNNING', 'gates': {
                f'gate_{i}': {'status': 'APPROVED', 'stage_id': stage, 'name': f'Gate {i}'}
                for i, stage in ((1, 2), (2, 3), (3, 7))}},
            'stages': {**{str(i): {'content': 'Document', 'status': 'COMPLETED', 'needs_execution': False}
                          for i in range(2, 10)},
                       '1': {'content': '# Intake\n## 3. Risks\nRisk detail', 'status': 'COMPLETED',
                             'needs_execution': False, 'clarifications': [
                                 {'id': 'Q-01', 'question': 'How?', 'answer': answer, 'recommendation': 'Default'}]}}, 'audit_log': []}

    async def intake(self, project, review=None, error=None):
        storage = MagicMock()
        state = copy.deepcopy(project)
        def save(value):
            nonlocal state
            state = copy.deepcopy(value)
        storage.get_project.side_effect = lambda _: copy.deepcopy(state)
        storage.save_project.side_effect = save
        reviewer = AsyncMock(return_value=review, side_effect=error)
        with patch('app.intake_service.project_storage', storage), \
             patch('app.orchestrator.project_storage', storage), \
             patch.object(auto_reviewer, 'review_artifact', reviewer):
            if error:
                with self.assertRaises(ValueError):
                    await reexecute_intake(project['id'])
            else:
                await reexecute_intake(project['id'])
        return state, reviewer

    async def test_review_failure_never_approves_and_revokes_downstream(self):
        state, _ = await self.intake(self.project(), error=ValueError('No reviewer'))
        self.assertTrue(state['stages']['1']['needs_execution'])
        self.assertNotEqual(state['stages']['1']['status'], 'COMPLETED')
        for key in ('gate_1', 'gate_2', 'gate_3'):
            self.assertEqual(state['workflow']['gates'][key]['status'], 'PENDING')
        self.assertEqual(state['stages']['2']['status'], 'NEEDS_RERUN')
        self.assertEqual(state['workflow']['current_stage'], 1)

    async def test_answers_do_not_override_reviewer_criticism(self):
        review = {'overall_score': 6.0, 'verdict': 'NEEDS_REVISION', 'critique_points': ['Missing security']}
        state, _ = await self.intake(self.project(), review=review)
        self.assertEqual(state['stages']['1']['review'], review)
        self.assertTrue(state['stages']['1']['needs_execution'])

    async def test_unanswered_or_empty_questions_cannot_complete_baseline(self):
        for empty in (False, True):
            project = self.project(answer='')
            if empty:
                project['stages']['1']['clarifications'] = []
            state, reviewer = await self.intake(project, review={'overall_score': 9, 'verdict': 'APPROVED'})
            self.assertEqual(state['stages']['1']['status'], 'REVISED')
            self.assertNotIn('Default', reviewer.call_args.kwargs['human_feedback'])

    async def test_success_requires_actual_review_and_invalidates_old_documents(self):
        state, _ = await self.intake(self.project(), review={'overall_score': 9, 'verdict': 'APPROVED'})
        self.assertEqual(state['stages']['1']['status'], 'COMPLETED')
        self.assertFalse(state['stages']['1']['needs_execution'])
        self.assertEqual(state['stages']['3']['status'], 'NEEDS_RERUN')

    def test_unanswered_recommendations_are_not_locked(self):
        content = apply_po_clarifications_to_markdown('# Intake', self.project('')['stages']['1']['clarifications'])
        self.assertIn('CHỜ XÁC NHẬN', content)
        self.assertNotIn('(LOCKED)', content)
        self.assertNotIn('ĐÃ ĐƯỢC PRODUCT OWNER PHÊ DUYỆT', content)

    async def test_default_gate_pin_is_rejected(self):
        project = self.project()
        project['workflow']['current_stage'] = 2
        with patch.dict(os.environ, {}, clear=True), \
             patch('app.orchestrator.project_storage') as storage, \
             patch.object(orchestrator, '_ensure_workspace_binding'):
            storage.get_project.return_value = project
            with self.assertRaises(GateAuthenticationError):
                await orchestrator.approve_gate(project['id'], 'gate_1', gate_pin='fox@123')
            storage.save_project.assert_not_called()

    def test_ddl_does_not_count_as_requirement_coverage(self):
        report = auto_reviewer.verify_cross_stage_traceability('REQ-01 REQ-02', 'CREATE TABLE unrelated(id int);', '')
        self.assertEqual(report['arch_coverage_percent'], 0)
        self.assertEqual(report['arch_missing'], ['REQ-01', 'REQ-02'])
        report = auto_reviewer.verify_cross_stage_traceability('REQ-01 REQ-02', 'REQ-01', '')
        self.assertEqual(report['arch_coverage_percent'], 50)

    async def test_stage_two_publishes_only_final_spec_snapshot(self):
        project = self.project()
        project['circuit_breaker'] = {}
        project['workflow']['current_stage'] = 2
        storage = MagicMock()
        storage.get_project.side_effect = lambda _: copy.deepcopy(project)
        storage.save_project.side_effect = lambda value, **kw: project.update(copy.deepcopy(value))
        draft = '| REQ-01 | Keep |\n| REQ-02 | Remove |'
        final = '| REQ-01 | Keep |'
        with patch('app.orchestrator.project_storage', storage), \
             patch('app.orchestrator.real_runner'), \
             patch('app.tmux_runner.tmux_harness.broadcast_stage_event'), \
             patch('app.orchestrator.send_desktop_notification'), \
             patch('app.orchestrator.pm_agent.generate_full_prd', AsyncMock(return_value=draft)), \
             patch('app.orchestrator.pm_agent.revise_section', AsyncMock(return_value=final)), \
             patch('app.ui_prototyper.ui_prototyper.generate_prototype', AsyncMock()), \
             patch.object(auto_reviewer, 'review_artifact', AsyncMock(side_effect=[
                 {'overall_score': 6, 'verdict': 'NEEDS_REVISION'},
                 {'overall_score': 9, 'verdict': 'APPROVED'}])):
            await orchestrator.run_stage(project['id'], 2)
        storage.save_spec_items.assert_called_once()
        call = storage.save_spec_items.call_args
        self.assertTrue(call.kwargs['snapshot'])
        self.assertEqual([item['item_id'] for item in call.args[1]], ['REQ-01'])
        self.assertEqual(project['stages']['2']['content'], final)

    async def test_architecture_revision_receives_document_tail(self):
        agent = ArchitectAgent()
        content = 'Architecture ' * 2000 + 'TAIL: Never allow public writes'
        with patch.object(agent, 'execute_task', AsyncMock(return_value='Revised ' * 100)) as generate:
            await agent.revise_section({}, content, [], [])
        self.assertIn(content, generate.call_args.args[0])

    async def test_architecture_generation_receives_prd_tail(self):
        agent = ArchitectAgent()
        content = 'Requirements ' * 2000 + 'TAIL: No payment processing'
        with patch.object(agent, 'execute_task', AsyncMock(return_value='Architecture ' * 100)) as generate:
            await agent.generate_section({}, 'Test', content)
        self.assertIn(content, generate.call_args.args[0])


class SpecSnapshotTests(unittest.TestCase):
    def test_removed_items_stay_out_of_latest_snapshot_and_history_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            backup = Path(directory) / 'projects.json'
            backup.write_text('{}')
            storage = ProjectStorage(str(Path(directory) / 'db.sqlite'), str(backup))
            old = [{'item_id': key, 'item_type': 'REQ', 'body': 'Original'} for key in ('REQ-01', 'REQ-02')]
            storage.save_spec_items('p', old, snapshot=True)
            storage.save_spec_items('other', old, snapshot=True)
            storage.save_spec_items('p', [dict(old[0], body='Revised')], snapshot=True)
            current = storage.get_spec_items('p')
            self.assertEqual([i['item_id'] for i in current], ['REQ-01'])
            self.assertEqual(current[0]['body'], 'Revised')
            self.assertEqual(len(storage.get_spec_items('p', version=1)), 2)
            storage.save_spec_items('p', [], snapshot=True)
            self.assertEqual(storage.get_spec_items('p'), [])
            self.assertEqual(len(storage.get_spec_items('other')), 2)
            storage.save_spec_items('p', old, snapshot=True)
            self.assertEqual(len(storage.get_spec_items('p')), 2)
