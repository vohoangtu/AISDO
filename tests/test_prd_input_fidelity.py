import unittest
from unittest.mock import AsyncMock, patch

from app.agents import PMAgent
from app.templates import get_sections_for_stage


class TestPRDInputFidelity(unittest.IsolatedAsyncioTestCase):
    async def test_generation_preserves_full_input_and_intake(self):
        agent = PMAgent()
        idea = 'Quản lý thư viện, không thanh toán. ' * 300 + 'Chỉ cho mượn tại quầy.'
        intake = 'Bối cảnh. ' * 900 + 'Giới hạn: không giao sách.'
        with patch.object(agent, 'execute_task', AsyncMock(return_value='PRD ' * 100)) as call:
            await agent.generate_full_prd('Thư viện', idea, 'enterprise', True, intake)
        prompt = call.call_args.args[0]
        self.assertIn(idea, prompt)
        self.assertIn(intake, prompt)
        self.assertIn('Đề xuất — cần xác nhận', prompt)

    async def test_failed_generation_does_not_publish_template(self):
        agent = PMAgent()
        for response in ('', 'Nội dung thiếu'):
            with self.subTest(response=response):
                with patch.object(agent, 'execute_task', AsyncMock(return_value=response)):
                    with self.assertRaises(ValueError):
                        await agent.generate_full_prd('Thư viện', 'Cho mượn sách', 'enterprise', True)
                    with self.assertRaises(ValueError):
                        await agent.generate_single_section(2, get_sections_for_stage(2)[0], 'Thư viện', 'Cho mượn sách')

    async def test_revision_retains_original_requirements_and_full_document(self):
        agent = PMAgent()
        document = 'Nội dung PRD. ' * 1500 + 'REQ cuối cùng'
        with patch.object(agent, 'execute_task', AsyncMock(return_value='Bản sửa ' * 100)) as call:
            await agent.revise_section({}, document, [], [], human_feedback='Bỏ đăng nhập',
                                       project_name='Thư viện', idea='Không có thanh toán')
        prompt = call.call_args.args[0]
        self.assertIn(document, prompt)
        self.assertIn('Không có thanh toán', prompt)
        self.assertIn('Bỏ đăng nhập', prompt)

    async def test_failed_revision_does_not_claim_changes(self):
        agent = PMAgent()
        with patch.object(agent, 'execute_task', AsyncMock(return_value='')):
            with self.assertRaises(ValueError):
                await agent.revise_section({}, 'PRD cũ', [], [], human_feedback='Bỏ đăng nhập')
