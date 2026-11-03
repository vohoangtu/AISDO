import copy
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.agents import PlannerAgent
from app.generation_errors import GenerationError
from app.planning_retry import planning_call
from app.orchestrator import SDCOrchestrator
from app.reviewer import auto_reviewer


def timeout():
    return GenerationError("AI_TIMEOUT", "timeout", "retry", engine="antigravity")


class PlanningRetryTests(unittest.IsolatedAsyncioTestCase):
    async def test_retries_only_failed_section(self):
        agent = PlannerAgent()
        agent.execute_task = AsyncMock(side_effect=[
            "WBS " * 100, timeout(), "RTM " * 100, "UAT " * 100,
        ])
        result = await agent.draft_tasks_modular("prd", "arch", "project")
        self.assertIn("WBS", result)
        self.assertIn("RTM", result)
        self.assertIn("UAT", result)
        calls = agent.execute_task.call_args_list
        self.assertEqual(len(calls), 4)
        self.assertEqual(calls[1], calls[2])
        self.assertNotEqual(calls[0], calls[1])

    async def test_second_timeout_reports_step_and_logs_safe_metadata(self):
        operation = AsyncMock(side_effect=timeout())
        with patch.dict("os.environ", {"AISDO_LLM_TIMEOUT_CAP": "7"}):
            with self.assertLogs("app.planning_retry", level="INFO") as logs:
                with self.assertRaises(GenerationError) as caught:
                    await planning_call("UAT", operation, timeout=600)
        self.assertEqual(operation.await_count, 2)
        self.assertEqual(caught.exception.code, "AI_TIMEOUT")
        self.assertEqual(caught.exception.engine, "antigravity")
        self.assertEqual(caught.exception.stage_id, 4)
        self.assertIn("UAT", caught.exception.message)
        self.assertTrue(all("timeout_seconds=7" in line for line in logs.output))
        self.assertTrue(all("elapsed_seconds=" in line for line in logs.output))

    async def test_non_timeout_errors_are_not_retried(self):
        for code in ("AI_AUTHENTICATION_FAILED", "AI_ENGINE_CONFIG_INVALID"):
            operation = AsyncMock(side_effect=GenerationError(code, "failed", "check"))
            with self.assertRaises(GenerationError):
                await planning_call("WBS", operation, timeout=600)
            operation.assert_awaited_once()

    async def test_review_retries_only_for_planning(self):
        for stage, count in ((4, 2), (3, 1)):
            with patch("app.reviewer.llm_client.chat_completion", AsyncMock(side_effect=timeout())) as call:
                with self.assertRaises(GenerationError):
                    await auto_reviewer.review_artifact(phase_num=stage, content="document", attempt_num=1)
            self.assertEqual(call.await_count, count)

    async def test_failed_review_or_revision_preserves_persisted_backlog(self):
        for failure_point in ("review", "revision"):
            project = {
                "id": "planning-timeout", "name": "Tuzy", "idea": "Storefront",
                "circuit_breaker": {}, "workflow": {"status": "RUNNING", "gates": {}},
                "stages": {"4": {"content": "previous plan", "status": "READY", "needs_execution": True}},
            }
            project["stages"].update({str(i): {"status": "COMPLETED", "content": ""} for i in (1, 2, 3)})
            storage = MagicMock()
            storage.get_project.side_effect = lambda _: copy.deepcopy(project)
            storage.save_project.side_effect = lambda value, **kw: project.update(copy.deepcopy(value))
            storage.get_wbs_tasks.return_value = []
            storage.get_spec_items.return_value = []
            review = AsyncMock(side_effect=timeout()) if failure_point == "review" else AsyncMock(
                return_value={"overall_score": 5, "verdict": "NEEDS_REVISION"})
            with patch("app.orchestrator.project_storage", storage), \
                 patch("app.orchestrator.real_runner"), \
                 patch("app.tmux_runner.tmux_harness.broadcast_stage_event"), \
                 patch("app.orchestrator.planner_agent.draft_tasks_modular", AsyncMock(return_value="new plan")), \
                 patch("app.orchestrator.planner_agent.extract_structured_tasks", return_value=[{"task_id": "TSK-01"}]), \
                 patch("app.orchestrator.auto_reviewer.review_artifact", review), \
                 patch("app.orchestrator.planner_agent.revise_tasks", AsyncMock(side_effect=timeout())):
                with self.assertRaises(GenerationError):
                    await SDCOrchestrator().run_stage(project["id"], 4)
            self.assertEqual(project["stages"]["4"]["content"], "previous plan")
            self.assertEqual(project["stages"]["4"]["status"], "FAILED")
            storage.save_wbs_tasks.assert_not_called()
            for call in storage.save_project.call_args_list:
                self.assertFalse(call.kwargs.get("task_updates"))
