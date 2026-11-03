import asyncio
import unittest
from unittest.mock import AsyncMock

from app.agents import PlannerAgent


class PlanningPromptFidelityTest(unittest.TestCase):
    def test_includes_complete_inputs_and_no_fixed_unrelated_modules(self):
        agent = PlannerAgent()
        agent.execute_task = AsyncMock(return_value="x" * 300)
        asyncio.run(agent.draft_tasks(
            "p" * 13000 + " END_PRD", "a" * 13000 + " END_ARCH",
            "Storefront", idea="INPUT-001: báo giá", tech_stack="php-vanilla",
        ))
        prompt = agent.execute_task.call_args.args[0]
        for value in ("END_PRD", "END_ARCH", "INPUT-001: báo giá", "php-vanilla"):
            self.assertIn(value, prompt)
        self.assertNotIn("REQ-01`..`REQ-08", prompt)
        self.assertNotIn("Analytics Engine & Observability Telemetry", prompt)
        self.assertIn("theo từng chức năng hoặc màn hình", prompt)
        self.assertIn("mã yêu cầu liên quan", prompt)

    def test_revision_keeps_all_three_sections(self):
        agent = PlannerAgent()
        agent.execute_task = AsyncMock(return_value="x" * 300)
        asyncio.run(agent.revise_tasks("x" * 13000 + " END_PLAN", [], []))
        prompt = agent.execute_task.call_args.args[0]
        self.assertIn("END_PLAN", prompt)
        self.assertIn("ba phần RTM, WBS và kế hoạch UAT", prompt)


if __name__ == "__main__":
    unittest.main()
