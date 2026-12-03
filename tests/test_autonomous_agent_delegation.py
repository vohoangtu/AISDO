"""Unit tests for Autonomous Agent CLI Delegation Architecture in AISDO.

Verifies:
1. EngineKind and EngineRouter support for agy, claude, codex, and orca.
2. WorkspaceAgentMission and WorkspaceAgentResult contracts.
3. Autonomous workspace agent delegation through EngineRouter.
4. Tmux persistent seat dispatching, pane buffer logging, and completion tracking.
5. Real execution runner (real_runner.execute_single_wbs_task) autonomous delegation and fallback.
6. Two-Agent TDD Maker-Checker workflow via Agent CLI seats.
"""
import asyncio
import os
import shutil
import tempfile
import unittest
import uuid
from unittest.mock import patch, AsyncMock, MagicMock

from app.engines.base import EngineKind, WorkspaceAgentMission, WorkspaceAgentResult
from app.engines.router import EngineRouter, engine_router
from app.engines.antigravity_engine import AntigravityEngine
from app.engines.claude_code_engine import ClaudeCodeEngine
from app.engines.codex_engine import CodexEngine
from app.engines.orca_engine import OrcaEngine
from app.tmux_runner import tmux_harness, TmuxAgentHarness
from app.agents import dev_agent, qa_agent
from app.real_runner import real_runner
from app.storage import project_storage


class TestAutonomousAgentDelegation(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="aisdo_agent_test_")
        self.project_id = "agent_" + uuid.uuid4().hex[:10]
        self.ws_path = os.path.join(self.test_dir, self.project_id)
        os.makedirs(os.path.join(self.ws_path, "src"), exist_ok=True)
        os.makedirs(os.path.join(self.ws_path, "tests"), exist_ok=True)
        real_runner.set_custom_workspace_path(self.project_id, self.ws_path)
        project_storage.save_project({
            "id": self.project_id,
            "name": "Agent delegation",
            "idea": "offline seat",
            "privacy_mode": False,
            "project_type": "enterprise",
        })

    def tearDown(self):
        real_runner.set_custom_workspace_path(self.project_id, "")
        if project_storage.get_project(self.project_id):
            project_storage.delete_project(self.project_id)
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_01_engine_kind_and_engines_initialization(self):
        """Verifies EngineKind contains all 4 major agent CLIs and router loads them."""
        self.assertEqual(EngineKind.ANTIGRAVITY.value, "antigravity")
        self.assertEqual(EngineKind.CLAUDE_CODE.value, "claude_code")
        self.assertEqual(EngineKind.CODEX.value, "codex")
        self.assertEqual(EngineKind.ORCA.value, "orca")
        self.assertEqual(EngineKind.MOCK.value, "mock")

        router = EngineRouter()
        status = router.get_status()
        self.assertIn("antigravity", status["engines"])
        self.assertIn("claude_code", status["engines"])
        self.assertIn("codex", status["engines"])
        self.assertIn("orca", status["engines"])
        self.assertIn("mock", status["engines"])

    def test_02_workspace_agent_mission_and_result_contract(self):
        """Verifies WorkspaceAgentMission dataclass fields and behavior."""
        mission = WorkspaceAgentMission(
            workspace_path=self.ws_path,
            task_id="TSK-AUTONOMOUS-01",
            task_title="Autonomous Payment Vault",
            module_name="payment_vault",
            tech_stack="python",
            action_type="CREATE",
            description="Secure tokenized payment storage with HMAC integrity check.",
            acceptance_criteria="Pass 100% unit tests, zero SAST violations.",
            bounded_context="payments",
            symbols_required=["PaymentVault", "TokenRecord"],
            test_runner_command="python -m unittest tests/test_payment_vault.py",
            seat_role="alex_dev",
            timeout_seconds=60
        )
        self.assertEqual(mission.task_id, "TSK-AUTONOMOUS-01")
        self.assertEqual(mission.seat_role, "alex_dev")
        self.assertIn("PaymentVault", mission.symbols_required)

        result = WorkspaceAgentResult(
            success=True,
            task_id="TSK-AUTONOMOUS-01",
            workspace_path=self.ws_path,
            engine_used="antigravity",
            seat_role="alex_dev",
            source_file=os.path.join(self.ws_path, "src", "payment_vault.py"),
            test_file=os.path.join(self.ws_path, "tests", "test_payment_vault.py"),
            test_passed=True,
            self_healed=True
        )
        self.assertTrue(result.success)
        self.assertTrue(result.test_passed)
        self.assertTrue(result.self_healed)

    def test_03_tmux_seat_mission_delegation(self):
        """Verifies Tmux persistent seat receives mission notification and logs progress."""
        mission = WorkspaceAgentMission(
            workspace_path=self.ws_path,
            task_id="TSK-SEAT-01",
            task_title="Seat Mission Test",
            module_name="seat_test",
            seat_role="alex_dev"
        )
        seat_res = tmux_harness.delegate_mission_to_seat("alex_dev", mission, self.project_id)
        self.assertEqual(seat_res["seat_id"], "alex_dev")
        self.assertEqual(seat_res["workspace_path"], self.ws_path)

        # Record completion
        tmux_harness.record_seat_completion("alex_dev", "TSK-SEAT-01", success=True, duration_ms=120.0, project_id=self.project_id)

    def test_04_engine_router_dispatch_workspace_agent(self):
        """Verifies EngineRouter delegates to the active engine and falls back cleanly."""
        mission = WorkspaceAgentMission(
            workspace_path=self.ws_path,
            task_id="TSK-ROUTER-01",
            task_title="Router Dispatch Test",
            module_name="router_test"
        )

        mock_success = WorkspaceAgentResult(
            success=True,
            task_id="TSK-ROUTER-01",
            workspace_path=self.ws_path,
            engine_used="antigravity",
            seat_role="alex_dev",
            test_passed=True
        )

        engine = engine_router.engines[EngineKind.ANTIGRAVITY]
        with patch.object(engine, "is_available", return_value=True), \
             patch.object(engine, "execute_workspace_agent", new_callable=AsyncMock) as mock_exec:
            mock_exec.return_value = mock_success
            res = asyncio.run(engine_router.dispatch_workspace_agent(mission, preferred=EngineKind.ANTIGRAVITY))
            self.assertTrue(res.success)
            self.assertEqual(res.engine_used, "antigravity")

    def test_05_real_runner_autonomous_agent_delegation_flow(self):
        """Verifies real_runner.execute_single_wbs_task uses autonomous Agent CLI delegation."""
        task = {
            "task_id": "TSK-AUTONOMOUS-DEV",
            "title": "Autonomous Order Processor",
            "module_name": "order_processor",
            "description": "Process customer orders and calculate sales tax.",
            "acceptance_criteria": "Verify order status transition and negative amount rejection.",
            "subsystem_id": "orders",
            "tdd_workflow": "two_agent"
        }

        mock_agent_res = WorkspaceAgentResult(
            success=True,
            task_id="TSK-AUTONOMOUS-DEV",
            workspace_path=self.ws_path,
            engine_used="antigravity",
            seat_role="alex_dev",
            test_passed=True,
            self_healed=True,
            duration_ms=450.0,
            stdout_content="Autonomous agent wrote order_processor.py and verified tests pass 100%."
        )

        # Create source and test on disk to simulate autonomous agent tool execution
        src_file = os.path.join(self.ws_path, "src", "order_processor.py")
        test_file = os.path.join(self.ws_path, "tests", "test_order_processor.py")
        with open(src_file, "w", encoding="utf-8") as f:
            f.write("class OrderProcessor:\n    def process(self, order_id: str) -> dict:\n        return {'order_id': order_id, 'status': 'PROCESSED'}\n")
        with open(test_file, "w", encoding="utf-8") as f:
            f.write("import unittest\nfrom src.order_processor import OrderProcessor\nclass TestOrder(unittest.TestCase):\n    def test_proc(self):\n        self.assertEqual(OrderProcessor().process('O-1')['status'], 'PROCESSED')\n")

        with patch.object(engine_router, "dispatch_workspace_agent", new_callable=AsyncMock) as mock_dispatch:
            mock_dispatch.return_value = mock_agent_res
            res = asyncio.run(real_runner.execute_single_wbs_task(
                project_id=self.project_id,
                project_name="E-Commerce Core",
                project_idea="Hệ thống bán hàng trực tuyến",
                task=task,
                update_codemap=False
            ))

        self.assertEqual(res["status"], "VERIFIED")
        self.assertTrue(res["test_passed"])
        self.assertEqual(res["developer"], "Alex (Senior Dev)")
        self.assertEqual(res["qa_lead"], "Charlie (QA Lead)")
        self.assertTrue(res["self_healed"])
        self.assertGreater(res["lines_of_code"], 0)

    def test_06_dev_and_qa_agent_delegation_methods(self):
        """Verifies DevAgent and QAAgent expose delegate_autonomous_task."""
        mission = WorkspaceAgentMission(
            workspace_path=self.ws_path,
            task_id="TSK-AGENT-METH",
            task_title="Agent Interface Test",
            module_name="agent_test"
        )
        with patch.object(engine_router, "dispatch_workspace_agent", new_callable=AsyncMock) as mock_disp:
            mock_disp.return_value = WorkspaceAgentResult(
                success=True, task_id="TSK-AGENT-METH", workspace_path=self.ws_path,
                engine_used="claude_code", seat_role="alex_dev", test_passed=True
            )
            dev_res = asyncio.run(dev_agent.delegate_autonomous_task(mission))
            self.assertTrue(dev_res.success)
            self.assertEqual(dev_res.engine_used, "claude_code")

            qa_res = asyncio.run(qa_agent.delegate_autonomous_task(mission))
            self.assertTrue(qa_res.success)

    def test_07_mock_engine_autonomous_workspace_execution(self):
        """Verifies MockComputeEngine correctly writes source & test and passes execution."""
        from app.engines.mock_engine import MockComputeEngine
        engine = MockComputeEngine()
        self.assertEqual(engine.engine_kind(), EngineKind.MOCK)
        self.assertTrue(engine.is_available())

        mission = WorkspaceAgentMission(
            workspace_path=self.ws_path,
            task_id="TSK-MOCK-EXEC",
            task_title="Mock Execution Task",
            module_name="billing_service",
            target_source_rel_path="src/billing_service.py",
            target_test_rel_path="tests/test_billing_service.py",
            tech_stack="python",
            action_type="CREATE"
        )
        res = asyncio.run(engine.execute_workspace_agent(mission))
        self.assertTrue(res.success)
        self.assertTrue(res.test_passed)
        self.assertEqual(res.engine_used, "mock")
        self.assertTrue(os.path.exists(os.path.join(self.ws_path, "src", "billing_service.py")))
        self.assertTrue(os.path.exists(os.path.join(self.ws_path, "tests", "test_billing_service.py")))

    def test_08_polyglot_and_nested_mission_path_specification(self):
        """Verifies polyglot path resolution seamlessly works with WorkspaceAgentMission."""
        src_file, test_file, test_fn = real_runner.resolve_task_file_paths(
            self.project_id,
            "services/audit_logger",
            tech_stack="go"
        )
        self.assertTrue(src_file.endswith("internal/services/audit_logger.go"))
        self.assertTrue(test_file.endswith("internal/services/audit_logger_test.go"))

        mission = WorkspaceAgentMission(
            workspace_path=self.ws_path,
            task_id="TSK-GO-01",
            task_title="Go Audit Logger",
            module_name="services/audit_logger",
            tech_stack="go",
            target_source_rel_path=os.path.relpath(src_file, self.ws_path),
            target_test_rel_path=os.path.relpath(test_file, self.ws_path)
        )
        self.assertEqual(mission.target_source_rel_path, "internal/services/audit_logger.go")
        self.assertEqual(mission.target_test_rel_path, "internal/services/audit_logger_test.go")

    def test_09_git_worktree_branch_preservation(self):
        """Verifies worktree creation and merge preserves active feature branch."""
        import subprocess
        subprocess.run(["git", "init", "-b", "feat/payment-v2", self.ws_path], check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "Test Runner"], cwd=self.ws_path, check=True)
        subprocess.run(["git", "config", "user.email", "test@aisdo.local"], cwd=self.ws_path, check=True)
        readme_file = os.path.join(self.ws_path, "README.md")
        with open(readme_file, "w", encoding="utf-8") as f:
            f.write("# Payment V2\n")
        subprocess.run(["git", "add", "README.md"], cwd=self.ws_path, check=True)
        subprocess.run(["git", "commit", "-m", "chore: initial commit"], cwd=self.ws_path, check=True)

        task = {
            "task_id": "TSK-WT-BRANCH",
            "title": "Worktree Branch Test",
            "module_name": "branch_test",
            "use_worktree": True
        }

        async def fake_dispatch(mission, preferred=None):
            s_file = os.path.join(mission.workspace_path, mission.target_source_rel_path or "src/branch_test.py")
            t_file = os.path.join(mission.workspace_path, mission.target_test_rel_path or "tests/test_branch_test.py")
            os.makedirs(os.path.dirname(s_file), exist_ok=True)
            os.makedirs(os.path.dirname(t_file), exist_ok=True)
            with open(s_file, "w", encoding="utf-8") as sf:
                sf.write("class BranchTest:\n    pass\n")
            with open(t_file, "w", encoding="utf-8") as tf:
                tf.write("import unittest\nfrom src.branch_test import BranchTest\nclass T(unittest.TestCase):\n    def test_ok(self):\n        self.assertTrue(True)\n")
            return WorkspaceAgentResult(
                success=True,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used="mock",
                seat_role=mission.seat_role,
                source_file=s_file,
                test_file=t_file,
                test_passed=True
            )

        with patch.object(engine_router, "dispatch_workspace_agent", side_effect=fake_dispatch):
            res = asyncio.run(real_runner.execute_single_wbs_task(
                project_id=self.project_id,
                project_name="Branch Test Proj",
                project_idea="Branch Test Idea",
                task=task,
                update_codemap=False
            ))

        self.assertEqual(res["status"], "VERIFIED")
        self.assertTrue(res["worktree_isolated"])
        proc = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=self.ws_path, capture_output=True, text=True)
        self.assertEqual(proc.stdout.strip(), "feat/payment-v2")

    def test_10_engine_router_fallback_chain(self):
        """Verifies that engine_router falls back when preferred engine fails."""
        mission = WorkspaceAgentMission(
            workspace_path=self.ws_path,
            task_id="TSK-FALLBACK-01",
            task_title="Fallback Test",
            module_name="fallback_mod",
            target_source_rel_path="src/fallback_mod.py",
            target_test_rel_path="tests/test_fallback_mod.py"
        )

        with patch.dict(os.environ, {"AISDO_ALLOW_MOCK_FALLBACK": "1"}):
            with patch.object(engine_router.engines[EngineKind.ANTIGRAVITY], "execute_workspace_agent", side_effect=RuntimeError("Agy down")):
                res = asyncio.run(engine_router.dispatch_workspace_agent(mission, preferred=EngineKind.ANTIGRAVITY))
                self.assertTrue(res.success)
                self.assertIn(res.engine_used, ["claude_code", "codex", "orca", "mock"])


if __name__ == "__main__":
    unittest.main()
