import sqlite3
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app.orchestrator import SDCOrchestrator
from app.storage import ProjectRevisionConflict, ProjectStorage


class TaskVerificationSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        backup = root / "projects.json"
        backup.write_text("{}", encoding="utf-8")
        self.storage = ProjectStorage(str(root / "projects.db"), str(backup))
        self.orchestrator = SDCOrchestrator()
        self.enterContext(patch("app.orchestrator.project_storage", self.storage))
        self.enterContext(patch("app.orchestrator.real_runner.sync_project_docs_to_workspace"))
        self.storage.save_project({
            "id": "live", "name": "Task verification project", "idea": "Verification fixture",
            "workflow": {"current_stage": 8, "status": "RUNNING", "gates": {
                f"gate_{index}": {"status": "APPROVED", "signature_ref": "signed", "stage_id": stage}
                for index, stage in ((1, 2), (2, 3), (3, 7))
            }},
            "stages": {str(stage): {"content": "baseline", "status": "COMPLETED", "needs_execution": False}
                       for stage in range(1, 10)},
        })
        for index, dependency in ((1, ""), (2, "TSK-01"), (3, "TSK-02"), (4, "")):
            self.storage.upsert_single_wbs_task("live", {
                "task_id": f"TSK-0{index}", "title": f"Task {index}", "module_name": f"module_{index}",
                "description": "original requirement", "acceptance_criteria": "original acceptance",
                "depends_on": dependency, "status": "VERIFIED", "tdd_workflow": "two_agent",
                "subsystem_id": "core", "source_file": f"src/module_{index}.py",
                "test_file": f"tests/test_module_{index}.py", "loc": 30, "git_commit": "old-proof",
            })

    def edit(self, **changes):
        return self.orchestrator.add_or_update_wbs_task("live", {"task_id": "TSK-01", **changes})

    def test_client_cannot_assign_verified_to_new_or_pending_task(self):
        with self.assertRaisesRegex(ValueError, "task runner"):
            self.orchestrator.add_or_update_wbs_task("live", {
                "task_id": "TSK-05", "title": "fabricated", "status": "VERIFIED",
            })
        task = self.storage.get_single_wbs_task("live", "TSK-01")
        self.storage.upsert_single_wbs_task("live", {**task, "status": "PENDING"})
        with self.assertRaisesRegex(ValueError, "task runner"):
            self.edit(status="VERIFIED")
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["status"], "PENDING")

    def test_module_change_revokes_task_descendants_and_release_gate(self):
        project = self.edit(module_name="new_module", status="VERIFIED")
        for task_id in ("TSK-01", "TSK-02", "TSK-03"):
            task = self.storage.get_single_wbs_task("live", task_id)
            self.assertEqual(task["status"], "PENDING")
            self.assertEqual(task["git_commit"], "")
            self.assertEqual(task["source_file"], "")
            self.assertEqual(task["loc"], 0)
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-04")["status"], "VERIFIED")
        self.assertEqual(project["workflow"]["gates"]["gate_3"]["status"], "PENDING")
        self.assertIsNone(project["workflow"]["gates"]["gate_3"]["signature_ref"])
        self.assertEqual(project["workflow"]["gates"]["gate_1"]["status"], "APPROVED")
        self.assertEqual(project["workflow"]["current_stage"], 4)
        self.assertTrue(project["stages"]["6"]["needs_execution"])
        self.assertNotIn("_clear_verification", project["stages"]["4"]["content"])

    def test_acceptance_change_invalidates_previous_proof(self):
        self.edit(acceptance_criteria="new acceptance")
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["status"], "PENDING")

    def test_metadata_only_edit_preserves_execution_proof(self):
        project = self.edit(priority="P2", points=8)
        task = self.storage.get_single_wbs_task("live", "TSK-01")
        self.assertEqual(task["status"], "VERIFIED")
        self.assertEqual(task["git_commit"], "old-proof")
        self.assertEqual(project["workflow"]["gates"]["gate_3"]["status"], "APPROVED")

    def test_tdd_workflow_is_saved_and_invalidates_prior_verification(self):
        self.edit(tdd_workflow="classic")
        task = self.storage.get_single_wbs_task("live", "TSK-01")
        self.assertEqual(task["tdd_workflow"], "classic")
        self.assertEqual(task["status"], "PENDING")

    def test_invalid_dependency_edit_never_changes_task_or_workflow(self):
        for dependency in ("TSK-99", "TSK-03"):
            with self.subTest(dependency=dependency), self.assertRaises(ValueError):
                self.edit(depends_on=dependency)
            self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["depends_on"], "")
            self.assertEqual(self.storage.get_project("live")["workflow"]["current_stage"], 8)

    def test_failed_project_save_rolls_back_task_changes_and_revocations(self):
        with self.storage._get_conn() as conn:
            conn.execute("""CREATE TRIGGER fail_project_update BEFORE UPDATE ON projects
                BEGIN SELECT RAISE(ABORT, 'simulated failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.edit(module_name="new_module")
        task = self.storage.get_single_wbs_task("live", "TSK-01")
        self.assertEqual(task["module_name"], "module_1")
        self.assertEqual(task["status"], "VERIFIED")
        self.assertEqual(self.storage.get_project("live")["workflow"]["current_stage"], 8)

    def test_stale_runner_result_cannot_restore_old_specification_or_verified_status(self):
        stale = self.storage.get_single_wbs_task("live", "TSK-01")
        self.edit(module_name="new_module")
        with self.assertRaises(ProjectRevisionConflict):
            self.storage.upsert_single_wbs_task("live", {**stale, "_expected_updated_at": stale["updated_at"]})
        saved = self.storage.get_single_wbs_task("live", "TSK-01")
        self.assertEqual(saved["module_name"], "new_module")
        self.assertEqual(saved["status"], "PENDING")

    def test_revision_conflict_leaves_task_tables_untouched(self):
        render = self.orchestrator._sync_wbs_table_into_stage4_doc

        def concurrent_change(*args, **kwargs):
            render(*args, **kwargs)
            latest = self.storage.get_project("live")
            latest["name"] = "concurrent change"
            self.storage.save_project(latest)

        with patch.object(self.orchestrator, "_sync_wbs_table_into_stage4_doc", side_effect=concurrent_change):
            with self.assertRaises(ProjectRevisionConflict):
                self.edit(module_name="new_module")
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["module_name"], "module_1")
        self.assertEqual(self.storage.get_project("live")["workflow"]["gates"]["gate_3"]["status"], "APPROVED")

    def test_referenced_task_cannot_be_deleted(self):
        with self.assertRaisesRegex(ValueError, "required by"):
            self.orchestrator.remove_wbs_task("live", "TSK-01")
        self.assertIsNotNone(self.storage.get_single_wbs_task("live", "TSK-01"))
        self.assertEqual(self.storage.get_project("live")["workflow"]["current_stage"], 8)

    def test_leaf_deletion_revokes_release_and_rejects_late_runner_result(self):
        stale = self.storage.get_single_wbs_task("live", "TSK-03")
        project = self.orchestrator.remove_wbs_task("live", "TSK-03")
        self.assertIsNone(self.storage.get_single_wbs_task("live", "TSK-03"))
        self.assertEqual(project["workflow"]["gates"]["gate_3"]["status"], "PENDING")
        self.assertEqual(project["workflow"]["current_stage"], 4)
        with self.assertRaises(ProjectRevisionConflict):
            self.storage.upsert_single_wbs_task("live", {**stale, "_expected_updated_at": stale["updated_at"]})

    def test_failed_deletion_does_not_remove_task_or_trash_its_files(self):
        with self.storage._get_conn() as conn:
            conn.execute("""CREATE TRIGGER fail_project_update BEFORE UPDATE ON projects
                BEGIN SELECT RAISE(ABORT, 'simulated failure'); END""")
        with patch("app.orchestrator.real_runner.trash_task_module_files") as trash:
            with self.assertRaises(sqlite3.IntegrityError):
                self.orchestrator.remove_wbs_task("live", "TSK-03", trash_files=True)
            trash.assert_not_called()
        self.assertIsNotNone(self.storage.get_single_wbs_task("live", "TSK-03"))
        self.assertEqual(self.storage.get_project("live")["workflow"]["current_stage"], 8)

    def test_stale_qa_batch_cannot_verify_edited_tasks_or_partially_commit(self):
        unrelated = self.storage.get_single_wbs_task("live", "TSK-04")
        self.storage.upsert_single_wbs_task("live", {**unrelated, "status": "PENDING"})
        qa_snapshot = self.storage.get_wbs_tasks("live")
        self.edit(module_name="new_module")
        project = self.storage.get_project("live")
        # Put a still-current task first: its update must roll back when a
        # later task no longer matches the snapshot that was tested.
        qa_snapshot.sort(key=lambda task: task["task_id"] != "TSK-04")
        updates = [{**task, "status": "VERIFIED", "_expected_updated_at": task["updated_at"]}
                   for task in qa_snapshot]
        with self.assertRaises(ProjectRevisionConflict):
            self.storage.save_project(project, task_updates=updates)
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-04")["status"], "PENDING")
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["module_name"], "new_module")

    def test_api_does_not_fill_omitted_edit_fields_with_creation_defaults(self):
        from app import main
        payload = main.WbsTaskPayload(title="Task 1")
        with patch.object(main.orchestrator, "add_or_update_wbs_task", return_value={}) as update:
            asyncio.run(main.update_project_task("live", "TSK-01", payload))
            update.assert_called_once_with("live", {"task_id": "TSK-01", "title": "Task 1"})

    def task_result(self):
        return {
            "status": "VERIFIED", "test_passed": True, "sast_passed": True,
            "source_file": "src/module_1.py", "test_file": "tests/test_module_1.py",
            "lines_of_code": 50, "git_commit": "new-proof", "evidence": "verified current code",
        }

    def test_targeted_rerun_revokes_system_qa_and_release_gate(self):
        with patch.object(self.orchestrator, "_ensure_workspace_binding"), \
             patch("app.orchestrator.activity_tracker"), \
             patch("app.orchestrator.real_runner.execute_single_wbs_task", new_callable=AsyncMock,
                   return_value=self.task_result()):
            project = asyncio.run(self.orchestrator.run_single_wbs_task("live", "TSK-01"))
        self.assertTrue(project["stages"]["6"]["needs_execution"])
        self.assertEqual(project["workflow"]["gates"]["gate_3"]["status"], "PENDING")
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["git_commit"], "new-proof")

    def test_direct_code_verification_is_atomic_with_qa_invalidation(self):
        with patch.object(self.orchestrator, "_ensure_workspace_binding"), \
             patch("app.orchestrator.real_runner.save_and_verify_task_code", return_value=self.task_result()):
            result = self.orchestrator.update_task_code("live", "TSK-01", "source", "tests")
        self.assertTrue(result["project"]["stages"]["6"]["needs_execution"])
        self.assertEqual(result["project"]["workflow"]["gates"]["gate_3"]["status"], "PENDING")

    def test_failed_targeted_result_save_does_not_commit_new_task_proof(self):
        with self.storage._get_conn() as conn:
            conn.execute("""CREATE TRIGGER fail_project_update BEFORE UPDATE ON projects
                BEGIN SELECT RAISE(ABORT, 'simulated failure'); END""")
        with patch.object(self.orchestrator, "_ensure_workspace_binding"), \
             patch("app.orchestrator.activity_tracker"), \
             patch("app.orchestrator.real_runner.execute_single_wbs_task", new_callable=AsyncMock,
                   return_value=self.task_result()):
            with self.assertRaises(sqlite3.IntegrityError):
                asyncio.run(self.orchestrator.run_single_wbs_task("live", "TSK-01"))
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["git_commit"], "old-proof")


if __name__ == "__main__":
    unittest.main()
