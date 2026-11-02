import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.engines.base import EngineInput, EngineKind, EngineOutput
from app.engines.openai_compat_engine import OpenAiCompatibleEngine
from app.engines.router import EngineRouter
from app.orchestrator import SDCOrchestrator
from app.privacy import project_privacy_mode_enabled, reset_project_privacy_mode, set_project_privacy_mode
from app.storage import ProjectRevisionConflict, ProjectStorage


class LivePrivacySecurityTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        backup = root / "projects.json"
        backup.write_text("{}", encoding="utf-8")
        self.storage = ProjectStorage(str(root / "projects.db"), str(backup))
        self.storage.save_project({"id": "live", "privacy_mode": False})
        storage_patch = patch("app.storage.project_storage", self.storage)
        storage_patch.start()
        self.addCleanup(storage_patch.stop)

    def context(self, enabled=False):
        token = set_project_privacy_mode(enabled, project_id="live")
        self.addCleanup(reset_project_privacy_mode, token)

    async def test_stale_stage_save_cannot_revert_settings_privacy_change(self):
        stale = self.storage.get_project("live")
        orchestrator = SDCOrchestrator()
        with patch("app.orchestrator.project_storage", self.storage), \
             patch.object(orchestrator, "_ensure_workspace_binding"):
            orchestrator.update_project_settings("live", {"privacy_mode": True})
        stale["stages"] = {"3": {"content": "late stage result"}}
        with self.assertRaises(ProjectRevisionConflict):
            self.storage.save_project(stale)
        self.assertTrue(self.storage.get_project_privacy_mode("live"))
        self.assertTrue(self.storage.get_project("live")["privacy_mode"])
        self.assertTrue(self.storage.load_all()["live"]["privacy_mode"])

    async def test_dispatch_observes_privacy_change_before_next_provider_call(self):
        self.context()
        remote = SimpleNamespace(is_available=lambda: True, execute=AsyncMock(
            return_value=EngineOutput("remote response")), execute_workspace_agent=AsyncMock())
        local = OpenAiCompatibleEngine()
        local.execute = AsyncMock(return_value=EngineOutput("local response"))
        router = EngineRouter.__new__(EngineRouter)
        router.config = {"active_engine": EngineKind.ANTIGRAVITY.value}
        router.engines = {EngineKind.ANTIGRAVITY: remote, EngineKind.OPENAI_COMPAT: local}
        self.assertEqual((await router.dispatch(EngineInput("prompt"))).stdout_content, "remote response")
        self.storage.save_project(self.storage.get_project("live"), privacy_mode=True)
        self.assertEqual((await router.dispatch(EngineInput("prompt"))).stdout_content, "local response")
        result = await router.dispatch_workspace_agent(SimpleNamespace(
            task_id="TSK-01", workspace_path="/unused", seat_role="dev",
        ))
        self.assertFalse(result.success)
        remote.execute.assert_awaited_once()
        remote.execute_workspace_agent.assert_not_awaited()
        local.execute.assert_awaited_once()

    async def test_copied_task_context_rechecks_policy_after_parent_request_ends(self):
        token = set_project_privacy_mode(False, project_id="live")
        ready = asyncio.Event()

        async def child():
            await ready.wait()
            return project_privacy_mode_enabled()

        task = asyncio.create_task(child())
        reset_project_privacy_mode(token)
        try:
            self.storage.save_project(self.storage.get_project("live"), privacy_mode=True)
            ready.set()
            self.assertTrue(await asyncio.wait_for(task, timeout=2))
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def test_missing_project_or_policy_read_failure_blocks_external_dispatch(self):
        self.context()
        with patch.object(self.storage, "get_project_privacy_mode", side_effect=RuntimeError("unavailable")):
            self.assertTrue(project_privacy_mode_enabled())
        self.storage.delete_project("live")
        self.assertTrue(project_privacy_mode_enabled())

    async def test_initial_private_context_cannot_be_relaxed_by_later_toggle(self):
        self.context(enabled=True)
        self.assertFalse(self.storage.get_project_privacy_mode("live"))
        self.assertTrue(project_privacy_mode_enabled())

    async def test_only_explicit_settings_change_can_disable_privacy(self):
        self.storage.save_project(self.storage.get_project("live"), privacy_mode=True)
        stale = self.storage.get_project("live")
        self.storage.save_project(stale, privacy_mode=False)
        stale["privacy_mode"] = True
        self.storage.save_project(stale)
        self.assertFalse(self.storage.get_project_privacy_mode("live"))


if __name__ == "__main__":
    unittest.main()
