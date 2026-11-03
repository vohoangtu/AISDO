import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from app.agents import planner_agent, PlannerAgent
from app.reviewer import auto_reviewer


class TestStep4EnterpriseScale(unittest.TestCase):
    def test_tasks_must_come_from_generated_wbs(self):
        tasks = [{"task_id": "TSK-01", "title": "Catalog ba cấp", "module_name": "catalog",
                  "description": "Quản lý danh mục sản phẩm ba cấp", "acceptance_criteria": "Lưu đúng ba cấp"}]
        extracted = planner_agent.extract_structured_tasks("```json\n" + json.dumps(tasks) + "\n```", "Tuzy")
        self.assertEqual(len(extracted), 1)
        self.assertEqual(extracted[0]["title"], "Catalog ba cấp")
        self.assertEqual(extracted[0]["description"], tasks[0]["description"])

    def test_invalid_wbs_does_not_create_enterprise_tasks(self):
        for text in ("", "```json\n[]\n```", "```json\n[invalid]\n```"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                planner_agent.extract_structured_tasks(text, "Tuzy")

    def test_traceability_reports_missing_requirements(self):
        trace = auto_reviewer.verify_cross_stage_traceability(
            "REQ-01: Catalog ba cấp\nREQ-02: Gallery", "REQ-01: Catalog API", "REQ-01: Catalog task")
        self.assertIn("REQ-02", trace["wbs_missing"])

    def test_draft_tasks_modular_executes_in_chunks_and_reports_progress(self):
        agent = PlannerAgent()
        progress_events = []

        tasks_payload = [
            {"task_id": "TSK-01", "title": "Domain Catalog", "module_name": "catalog",
             "description": "Quản lý danh mục sản phẩm ba cấp", "acceptance_criteria": "Lưu đúng ba cấp trong cơ sở dữ liệu"}
        ]
        wbs_mock_content = (
            "## 2. Phân Rã Sprint Backlog (WBS), Phụ Thuộc & Chiến Lược Kiểm Thử 8 Biên (ECC TDD)\n"
            "| Task ID | Module | Mô tả | Chi tiết hoàn thành |\n"
            "| TSK-01 | catalog | Quản lý danh mục | Lưu 3 cấp |\n\n"
            "```json\n" + json.dumps(tasks_payload, indent=2) + "\n```"
        )
        rtm_mock_content = (
            "## 1. Ma Trận Truy Vết Yêu Cầu Đầu Cuối (RTM Matrix)\n"
            "| Mã REQ | User Story | Kiến trúc | Task WBS | Kịch bản UAT |\n"
            "| REQ-01 | US-01 | Catalog Module | TSK-01 | UAT-01 |\n"
            "Đảm bảo truy vết 100% các yêu cầu nghiệp vụ doanh nghiệp."
        )
        uat_mock_content = (
            "## 3. Kế Hoạch Kiểm Thử Tổng Thể & Kịch Bản Nghiệm Thu UAT (Master Test Plan & UAT)\n"
            "| Mã UAT | REQ | Tiền điều kiện | Các bước | Kỳ vọng |\n"
            "| UAT-01 | REQ-01 | DB ready | Thêm danh mục | Thành công |\n"
            "Kế hoạch kiểm thử bao phủ toàn diện các ca kiểm thử biên."
        )

        async def mock_execute(prompt, **kwargs):
            if "Tiêu đề phần: `## 2." in prompt:
                return wbs_mock_content
            elif "Tiêu đề phần: `## 1." in prompt:
                return rtm_mock_content
            else:
                return uat_mock_content

        agent.execute_task = AsyncMock(side_effect=mock_execute)

        full_doc = asyncio.run(agent.draft_tasks_modular(
            prd_content="PRD " * 500,
            arch_content="ARCH " * 500,
            project_name="Tuzy Studio",
            idea="INPUT-001: Bán dịch vụ web",
            tech_stack="python-fastapi",
            scale_tier="1k",
            on_progress=lambda step, msg: progress_events.append((step, msg))
        ))

        self.assertEqual(len(progress_events), 3)
        self.assertEqual(progress_events[0][0], 1)
        self.assertEqual(progress_events[1][0], 2)
        self.assertEqual(progress_events[2][0], 3)
        self.assertIn("## 1. Ma Trận Truy Vết", full_doc)
        self.assertIn("## 2. Phân Rã Sprint Backlog", full_doc)
        self.assertIn("## 3. Kế Hoạch Kiểm Thử", full_doc)

        extracted = agent.extract_structured_tasks(full_doc, "Tuzy Studio")
        self.assertEqual(len(extracted), 1)
        self.assertEqual(extracted[0]["task_id"], "TSK-01")

    def test_planner_generate_single_section_filters_bloated_context(self):
        agent = PlannerAgent()
        captured_prompts = []

        async def mock_execute(prompt, **kwargs):
            captured_prompts.append(prompt)
            return (
                "## 2. Phân Rã WBS\n"
                "Nội dung phân rã WBS chi tiết cho hệ thống enterprise, đáp ứng đầy đủ các yêu cầu "
                "về kiến trúc, độ chịu tải và kiểm thử biên theo tiêu chuẩn quy định."
            )

        agent.execute_task = AsyncMock(side_effect=mock_execute)

        # Huge PRD and Arch (> 60KB total)
        huge_prd = "## 4. Danh Mục Yêu Cầu\n| REQ-01 | Web |\n\n" + ("x" * 40000)
        huge_arch = "## 3. Bản Vẽ Triển Khai\n| file.py | Code |\n\n" + ("y" * 40000)

        res = asyncio.run(agent.generate_single_section(
            section_spec={"key": "wbs_sprint", "title": "2. Phân Rã WBS", "prompt": "Phân rã task"},
            project_name="Tuzy Studio",
            prd_content=huge_prd,
            arch_content=huge_arch,
            tech_stack="python-fastapi"
        ))

        self.assertTrue(res.startswith("## 2. Phân Rã WBS"))
        prompt = captured_prompts[0]
        # Verify prompt size is kept bounded and does not contain all 80k characters
        self.assertLess(len(prompt), 35000)
        self.assertIn("python-fastapi", prompt)
