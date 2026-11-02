import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app import main
from app.orchestrator import SDCOrchestrator
from app.storage import ProjectRevisionConflict, ProjectStorage


class TargetedExecutionSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        backup = self.root / "projects.json"
        backup.write_text("{}", encoding="utf-8")
        self.storage = ProjectStorage(str(self.root / "projects.db"), str(backup))
        self.orchestrator = SDCOrchestrator()
        for target, value in (("app.main.project_storage", self.storage),
                              ("app.orchestrator.project_storage", self.storage),
                              ("app.main.orchestrator", self.orchestrator)):
            self.enterContext(patch(target, value))
        self.enterContext(patch.object(self.orchestrator, "_ensure_workspace_binding"))
        self.enterContext(patch("app.orchestrator.real_runner.sync_project_docs_to_workspace"))
        self.enterContext(patch("app.orchestrator.activity_tracker"))
        self.enterContext(patch("app.main.run_blocking_operation", side_effect=self.dispatch))
        project = {
            "id": "live", "name": "Targeted execution fixture", "idea": "Current requirements", "status": "COMPLETED",
            "circuit_breaker": {"is_tripped": False},
            "workflow": {"current_stage": 8, "status": "COMPLETED", "gates": {}},
            "stages": {str(stage): {"content": "baseline", "status": "COMPLETED", "needs_execution": False}
                       for stage in range(1, 10)},
        }
        for index, stage in ((1, 2), (2, 3), (3, 7)):
            gate = f"gate_{index}"
            signature = self.storage.generate_gate_hmac("live", gate, "baseline", "CTO", "now", "APPROVED", "")
            project["workflow"]["gates"][gate] = {
                "name": f"Gate {index}", "stage_id": stage, "status": "APPROVED", "signature_ref": signature,
                "approver_id": "CTO", "decided_at": "now", "comment": "",
            }
            self.storage.append_audit_event(project, {"action": "GATE_APPROVED", "details": f"approval [{signature}]"})
        self.storage.save_project(project)
        for index, dependency in ((1, ""), (2, "TSK-01"), (3, "TSK-02"), (4, "")):
            self.storage.upsert_single_wbs_task("live", {
                "task_id": f"TSK-0{index}", "title": f"Task {index}", "module_name": f"module_{index}",
                "depends_on": dependency, "status": "VERIFIED", "source_file": f"src/module_{index}.py",
                "test_file": f"tests/test_module_{index}.py", "loc": 30, "git_commit": "old-proof",
            })
        self.assertTrue(self.storage.verify_gate_approval("live", self.storage.get_project("live"), "gate_3"))

    @staticmethod
    async def dispatch(operation, *args, **kwargs):
        return operation(*args, **kwargs)

    @staticmethod
    def result(task=None, **changes):
        task = task or {"task_id": "TSK-01", "module_name": "module_1"}
        return {
            "task_id": task["task_id"], "status": "VERIFIED", "test_passed": True, "sast_passed": True,
            "source_file": f"src/{task['module_name']}.py", "test_file": f"tests/test_{task['module_name']}.py",
            "lines_of_code": 50, "git_commit": "fresh-proof", "evidence": "fresh unit test evidence", **changes,
        }

    def assert_pending(self, *ids):
        for task_id in ids:
            task = self.storage.get_single_wbs_task("live", task_id)
            self.assertEqual(task["status"], "PENDING")
            self.assertEqual(task["git_commit"], "")
            self.assertEqual(task["source_file"], "")
            self.assertEqual(task["test_file"], "")
            self.assertEqual(task["loc"], 0)

    def assert_release_blocked(self):
        project = self.storage.get_project("live")
        self.assertFalse(self.storage.verify_gate_approval("live", project, "gate_3"))
        self.assertTrue(self.storage.verify_gate_approval("live", project, "gate_1"))
        self.assertTrue(self.storage.verify_gate_approval("live", project, "gate_2"))
        self.assertTrue(project["stages"]["6"]["needs_execution"])
        return project

    def fail_project_saves(self):
        with self.storage._get_conn() as conn:
            conn.execute("""CREATE TRIGGER fail_project_update BEFORE UPDATE ON projects
                BEGIN SELECT RAISE(ABORT, 'simulated failure'); END""")

    def test_runner_partial_write_exception_cannot_keep_old_task_or_release_proof(self):
        async def fail(**kwargs):
            self.assert_pending("TSK-01", "TSK-02", "TSK-03")
            self.assert_release_blocked()
            (self.root / "partial-source.py").write_text("partial new source", encoding="utf-8")
            raise RuntimeError("runner failed after writing")

        with patch("app.orchestrator.real_runner.execute_single_wbs_task", side_effect=fail), self.assertRaises(RuntimeError):
            asyncio.run(self.orchestrator.run_single_wbs_task("live", "TSK-01"))
        self.assertTrue((self.root / "partial-source.py").exists())
        self.assert_pending("TSK-01", "TSK-02", "TSK-03")
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-04")["status"], "VERIFIED")
        self.assert_release_blocked()

    def test_manual_partial_write_exception_keeps_task_and_dependents_unverified(self):
        def fail(**kwargs):
            self.assert_pending("TSK-01", "TSK-02", "TSK-03")
            self.assert_release_blocked()
            raise RuntimeError("test runner unavailable after saving source")

        with patch("app.orchestrator.real_runner.save_and_verify_task_code", side_effect=fail), self.assertRaises(RuntimeError):
            self.orchestrator.update_task_code("live", "TSK-01", "source", "tests")
        self.assert_pending("TSK-01", "TSK-02", "TSK-03")
        self.assert_release_blocked()

    def test_failed_preexecution_commit_prevents_both_runner_and_code_editor_writes(self):
        self.fail_project_saves()
        with patch("app.orchestrator.real_runner.execute_single_wbs_task", new_callable=AsyncMock) as execute:
            with self.assertRaises(sqlite3.IntegrityError):
                asyncio.run(self.orchestrator.run_single_wbs_task("live", "TSK-01"))
            execute.assert_not_awaited()
        with patch("app.orchestrator.real_runner.save_and_verify_task_code") as save:
            with self.assertRaises(sqlite3.IntegrityError):
                self.orchestrator.update_task_code("live", "TSK-01", "source", "tests")
            save.assert_not_called()
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["status"], "VERIFIED")
        self.assertTrue(self.storage.verify_gate_approval("live", self.storage.get_project("live"), "gate_3"))

    def test_failed_result_commit_cannot_restore_old_proof_after_runner_changed_files(self):
        async def fail_final_save(**kwargs):
            self.fail_project_saves()
            return self.result()

        with patch("app.orchestrator.real_runner.execute_single_wbs_task", side_effect=fail_final_save), \
             self.assertRaises(sqlite3.IntegrityError):
            asyncio.run(self.orchestrator.run_single_wbs_task("live", "TSK-01"))
        self.assert_pending("TSK-01", "TSK-02", "TSK-03")
        self.assert_release_blocked()

    def test_failed_manual_result_commit_leaves_durable_revocation_in_place(self):
        def fail_final_save(**kwargs):
            self.fail_project_saves()
            return self.result()

        with patch("app.orchestrator.real_runner.save_and_verify_task_code", side_effect=fail_final_save), \
             self.assertRaises(sqlite3.IntegrityError):
            self.orchestrator.update_task_code("live", "TSK-01", "source", "tests")
        self.assert_pending("TSK-01", "TSK-02", "TSK-03")
        self.assert_release_blocked()

    def test_successful_targeted_run_does_not_reverify_transitive_dependents(self):
        with patch("app.orchestrator.real_runner.execute_single_wbs_task", new_callable=AsyncMock, return_value=self.result()):
            project = asyncio.run(self.orchestrator.run_single_wbs_task("live", "TSK-01"))
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["status"], "VERIFIED")
        self.assert_pending("TSK-02", "TSK-03")
        self.assertTrue(project["stages"]["5"]["needs_execution"])
        self.assertFalse(project["stages"]["5"]["execution_passed"])
        with self.assertRaisesRegex(ValueError, "chưa được thực thi hoàn tất"):
            asyncio.run(self.orchestrator.run_stage("live", 6))

    def test_pending_batch_can_reverify_dependency_chain_without_resetting_upstream_proof(self):
        seen = []

        async def implement(**kwargs):
            task = kwargs["task"]
            seen.append(task["task_id"])
            for dependency in task["depends_on"].split():
                self.assertEqual(self.storage.get_single_wbs_task("live", dependency)["status"], "VERIFIED")
            return self.result(task)

        async def scenario():
            await self.orchestrator.run_single_wbs_task("live", "TSK-01")
            return await self.orchestrator.run_pending_wbs_tasks("live")

        with patch("app.orchestrator.real_runner.execute_single_wbs_task", side_effect=implement):
            project = asyncio.run(scenario())
        self.assertEqual(seen, ["TSK-01", "TSK-02", "TSK-03"])
        self.assertEqual(project["stages"]["5"]["status"], "COMPLETED")
        self.assertFalse(project["stages"]["5"]["needs_execution"])
        self.assertTrue(project["stages"]["6"]["needs_execution"])
        self.assert_release_blocked()

    def test_batch_plan_includes_verified_descendants_that_will_be_invalidated(self):
        task = self.storage.get_single_wbs_task("live", "TSK-01")
        self.storage.upsert_single_wbs_task("live", {**task, "status": "PENDING"})
        seen = []

        async def implement(**kwargs):
            task = kwargs["task"]
            seen.append(task["task_id"])
            return self.result(task)

        with patch("app.orchestrator.real_runner.execute_single_wbs_task", side_effect=implement):
            project = asyncio.run(self.orchestrator.run_pending_wbs_tasks("live"))
        self.assertEqual(seen, ["TSK-01", "TSK-02", "TSK-03"])
        self.assertEqual(project["stages"]["5"]["status"], "COMPLETED")

    def test_scope_filter_cannot_reuse_dependency_that_this_batch_will_invalidate(self):
        for index, sprint in ((1, "v1"), (2, "v2"), (3, "v1"), (4, "v2")):
            task = self.storage.get_single_wbs_task("live", f"TSK-0{index}")
            self.storage.upsert_single_wbs_task("live", {
                **task, "sprint_version": sprint, "status": "PENDING" if index == 1 else "VERIFIED",
            })
        with patch("app.orchestrator.real_runner.execute_single_wbs_task", new_callable=AsyncMock) as execute:
            with self.assertRaisesRegex(ValueError, "unverified or missing dependencies"):
                asyncio.run(self.orchestrator.run_pending_wbs_tasks("live", sprint_version="v1"))
            execute.assert_not_awaited()

    def test_declared_verified_result_with_failed_unit_test_cannot_grant_verification(self):
        with patch("app.orchestrator.real_runner.execute_single_wbs_task", new_callable=AsyncMock,
                   return_value=self.result(test_passed=False)):
            project = asyncio.run(self.orchestrator.run_single_wbs_task("live", "TSK-01"))
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["status"], "FAILED")
        self.assertTrue(project["stages"]["5"]["needs_execution"])

    def test_manual_edit_with_failed_sast_cannot_grant_verification(self):
        with patch("app.orchestrator.real_runner.save_and_verify_task_code", return_value=self.result(sast_passed=False)):
            result = self.orchestrator.update_task_code("live", "TSK-01", "source", "tests")
        self.assertEqual(result["verification"]["status"], "IMPLEMENTED")
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["status"], "IMPLEMENTED")
        self.assert_pending("TSK-02", "TSK-03")

    def test_missing_commit_cannot_back_a_verified_task(self):
        with patch("app.orchestrator.real_runner.execute_single_wbs_task", new_callable=AsyncMock,
                   return_value=self.result(git_commit="NONE")):
            asyncio.run(self.orchestrator.run_single_wbs_task("live", "TSK-01"))
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["status"], "IMPLEMENTED")
        self.assert_release_blocked()

    def test_manual_edit_of_dependent_with_unverified_prerequisite_stays_implemented(self):
        task = self.storage.get_single_wbs_task("live", "TSK-01")
        self.storage.upsert_single_wbs_task("live", {**task, "status": "PENDING"})
        with patch("app.orchestrator.real_runner.save_and_verify_task_code",
                   return_value=self.result(self.storage.get_single_wbs_task("live", "TSK-02"))):
            result = self.orchestrator.update_task_code("live", "TSK-02", "source", "tests")
        self.assertEqual(result["verification"]["status"], "IMPLEMENTED")
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-02")["status"], "IMPLEMENTED")
        self.assert_pending("TSK-03")
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-04")["status"], "VERIFIED")

    def test_late_result_cannot_overwrite_specification_changed_during_execution(self):
        async def edit_during_run(**kwargs):
            self.orchestrator.add_or_update_wbs_task("live", {"task_id": "TSK-01", "module_name": "new_requirement"})
            return self.result()

        with patch("app.orchestrator.real_runner.execute_single_wbs_task", side_effect=edit_during_run), \
             self.assertRaises(ProjectRevisionConflict):
            asyncio.run(self.orchestrator.run_single_wbs_task("live", "TSK-01"))
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["module_name"], "new_requirement")
        self.assert_pending("TSK-01", "TSK-02", "TSK-03")

    def test_cancelled_runner_keeps_lock_until_cleanup_finishes_and_proof_revoked(self):
        async def scenario():
            started, release = asyncio.Event(), asyncio.Event()

            async def execute(**kwargs):
                started.set()
                try:
                    await asyncio.Future()
                finally:
                    await release.wait()

            with patch("app.orchestrator.real_runner.execute_single_wbs_task", side_effect=execute):
                operation = asyncio.create_task(self.orchestrator.run_single_wbs_task("live", "TSK-01"))
                await started.wait()
                operation.cancel()
                await asyncio.sleep(0)
                self.assertTrue(self.orchestrator._get_lock("live").locked())
                self.assert_pending("TSK-01", "TSK-02", "TSK-03")
                release.set()
                with self.assertRaises(asyncio.CancelledError):
                    await operation
                self.assertFalse(self.orchestrator._get_lock("live").locked())
        asyncio.run(scenario())
        self.assert_release_blocked()

    def test_manual_code_endpoint_waits_for_current_project_runner(self):
        async def scenario():
            started, release = asyncio.Event(), asyncio.Event()

            async def execute(**kwargs):
                started.set()
                await release.wait()
                return self.result()

            def save(**kwargs):
                self.assertTrue(self.orchestrator._get_lock("live").locked())
                return self.result(kwargs["task"])

            with patch("app.orchestrator.real_runner.execute_single_wbs_task", side_effect=execute), \
                 patch("app.orchestrator.real_runner.save_and_verify_task_code", side_effect=save) as write:
                runner = asyncio.create_task(self.orchestrator.run_single_wbs_task("live", "TSK-01"))
                await started.wait()
                editor = asyncio.create_task(main.update_single_task_code("live", "TSK-04", main.TaskCodeUpdatePayload(
                    source_code="source", test_code="tests",
                )))
                await asyncio.sleep(0)
                write.assert_not_called()
                release.set()
                await runner
                await editor
                write.assert_called_once()
        asyncio.run(scenario())

    def test_manual_workspace_test_revokes_proof_before_test_can_modify_files(self):
        def test_run(**kwargs):
            self.assertTrue(self.orchestrator._get_lock("live").locked())
            self.assert_pending("TSK-01", "TSK-02", "TSK-03", "TSK-04")
            self.assert_release_blocked()
            return {"passed": True}

        with patch("app.main.real_runner.run_single_test_file", side_effect=test_run):
            result = asyncio.run(main.run_workspace_test("live", main.WorkspaceRunTestPayload(test_path="tests/test_module_1.py")))
        self.assertTrue(result["passed"])
        self.assert_pending("TSK-01", "TSK-02", "TSK-03", "TSK-04")

    def test_manual_workspace_test_error_keeps_proof_revoked(self):
        with patch("app.main.real_runner.run_single_test_file", side_effect=RuntimeError("test changed a file then failed")), \
             self.assertRaises(main.HTTPException):
            asyncio.run(main.run_workspace_test("live", main.WorkspaceRunTestPayload(test_path="tests/test_module_1.py")))
        self.assert_pending("TSK-01", "TSK-02", "TSK-03", "TSK-04")
        self.assert_release_blocked()


if __name__ == "__main__":
    unittest.main()
