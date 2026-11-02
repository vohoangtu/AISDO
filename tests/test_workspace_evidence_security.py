import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from app import main
from app.orchestrator import SDCOrchestrator
from app.real_runner import RealExecutionRunner
from app.storage import ProjectRevisionConflict, ProjectStorage
from app.templates import STAGE_DOC_REGISTRY


class WorkspaceEvidenceSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        backup = self.root / "projects.json"
        backup.write_text("{}", encoding="utf-8")
        self.storage = ProjectStorage(str(self.root / "projects.db"), str(backup))
        self.orchestrator = SDCOrchestrator()
        self.enterContext(patch("app.main.project_storage", self.storage))
        self.enterContext(patch("app.orchestrator.project_storage", self.storage))
        self.enterContext(patch("app.main.orchestrator", self.orchestrator))
        self.enterContext(patch.object(self.orchestrator, "_ensure_workspace_binding"))
        self.enterContext(patch("app.main.run_blocking_operation", side_effect=self.dispatch))
        self.storage.save_project({
            "id": "live", "name": "Workspace evidence fixture", "idea": "Current code",
            "workflow": {"current_stage": 8, "status": "RUNNING", "gates": {
                f"gate_{index}": {"status": "APPROVED", "signature_ref": "signed", "stage_id": stage}
                for index, stage in ((1, 2), (2, 3), (3, 7))
            }},
            "stages": {str(stage): {"content": "baseline", "status": "COMPLETED", "needs_execution": False}
                       for stage in range(1, 10)},
        })
        for index in (1, 2):
            self.storage.upsert_single_wbs_task("live", {
                "task_id": f"TSK-0{index}", "title": f"Task {index}", "module_name": f"module_{index}",
                "status": "VERIFIED", "source_file": f"src/module_{index}.py",
                "test_file": f"tests/test_module_{index}.py", "loc": 30, "git_commit": "old-proof",
            })

    @staticmethod
    async def dispatch(operation, *args, **kwargs):
        return operation(*args, **kwargs)

    def assert_revoked(self, earliest_stage=4):
        project = self.storage.get_project("live")
        for task in self.storage.get_wbs_tasks("live"):
            self.assertEqual(task["status"], "PENDING")
            for field in ("source_file", "test_file", "git_commit"):
                self.assertEqual(task[field], "")
            self.assertEqual(task["loc"], 0)
        for index, stage in ((1, 2), (2, 3), (3, 7)):
            gate = project["workflow"]["gates"][f"gate_{index}"]
            self.assertEqual(gate["status"], "PENDING" if stage >= earliest_stage else "APPROVED")
            if stage >= earliest_stage:
                self.assertIsNone(gate["signature_ref"])
        self.assertEqual(project["workflow"]["current_stage"], earliest_stage)
        for stage in range(earliest_stage if earliest_stage < 4 else 5, 10):
            self.assertTrue(project["stages"][str(stage)]["needs_execution"])
        return project

    def checked_operation(self, earliest_stage=4, result=None):
        def operation(**kwargs):
            self.assert_revoked(earliest_stage)
            self.assertTrue(self.orchestrator._get_lock("live").locked())
            self.assertEqual(kwargs["project_id"], "live")
            return result if result is not None else {"success": True}
        return operation

    def make_runner(self, *, git=False):
        workspaces = self.root / "workspaces"
        workspace = workspaces / "live"
        (workspace / "src").mkdir(parents=True)
        runner = RealExecutionRunner(str(workspaces), str(self.root / "releases"))
        self.enterContext(patch("app.main.real_runner", runner))
        self.enterContext(patch("app.orchestrator.real_runner", runner))
        if git:
            for args in (["init", "-b", "main"], ["config", "user.name", "Test"],
                         ["config", "user.email", "test@example.invalid"]):
                runner._run_git_checked(str(workspace), args)
        return runner, workspace

    def test_write_commits_revocation_before_touching_source(self):
        with patch.object(main.real_runner, "write_workspace_file", side_effect=self.checked_operation()) as write:
            result = asyncio.run(main.update_workspace_file("live", main.WorkspaceFileUpdatePayload(
                path="src/module_1.py", content="new source",
            )))
        self.assertTrue(result["success"])
        write.assert_called_once_with(project_id="live", rel_path="src/module_1.py", content="new source", commit_msg="")
        self.assert_revoked()

    def test_delete_revokes_other_tasks_that_may_depend_on_deleted_source(self):
        with patch.object(main.real_runner, "delete_workspace_file", side_effect=self.checked_operation()):
            asyncio.run(main.delete_workspace_file_endpoint("live", "src/module_1.py", None))
        self.assert_revoked()

    def test_discard_one_source_file_revokes_system_qa(self):
        with patch.object(main.real_runner, "discard_workspace_changes", side_effect=self.checked_operation()):
            asyncio.run(main.discard_workspace_endpoint("live", main.WorkspaceDiscardPayload(path="src/module_1.py")))
        self.assert_revoked()

    def test_full_discard_also_revokes_document_gates(self):
        with patch.object(main.real_runner, "discard_workspace_changes", side_effect=self.checked_operation(1)):
            asyncio.run(main.discard_workspace_endpoint("live", main.WorkspaceDiscardPayload()))
        self.assert_revoked(1)

    def test_prd_file_write_requires_prd_reexecution_before_new_signature(self):
        path = f"docs/{STAGE_DOC_REGISTRY[2]['filename']}"
        with patch.object(main.real_runner, "write_workspace_file", side_effect=self.checked_operation(2)):
            asyncio.run(main.update_workspace_file("live", main.WorkspaceFileUpdatePayload(path=path, content="changed PRD")))
        self.assert_revoked(2)

    def test_alternate_separator_cannot_bypass_architecture_gate_invalidation(self):
        path = f"docs\\{STAGE_DOC_REGISTRY[3]['filename']}"
        with patch.object(main.real_runner, "write_workspace_file", side_effect=self.checked_operation(3)):
            asyncio.run(main.update_workspace_file("live", main.WorkspaceFileUpdatePayload(path=path, content="changed architecture")))
        self.assert_revoked(3)

    def test_branch_switch_revokes_approvals_before_git_operation(self):
        with patch.object(self.orchestrator, "switch_or_create_git_branch", side_effect=self.checked_operation(1)):
            asyncio.run(main.switch_or_create_git_branch("live", main.GitBranchPayload(branch_name="other")))
        self.assert_revoked(1)

    def test_pull_revokes_approvals_before_merge_even_without_file_api(self):
        with patch.object(self.orchestrator, "sync_project_git_remote", side_effect=self.checked_operation(1)):
            asyncio.run(main.sync_project_git_remote("live", main.GitRemotePayload(action="pull")))
        self.assert_revoked(1)

    def test_status_remote_config_and_push_keep_existing_proof(self):
        before = self.storage.get_project("live")["_storage_revision"]
        with patch.object(self.orchestrator, "sync_project_git_remote", return_value={"ok": True}) as sync:
            for action in ("status", "set_remote", "push"):
                with self.subTest(action=action):
                    asyncio.run(main.sync_project_git_remote("live", main.GitRemotePayload(action=action)))
                    self.assertEqual(self.storage.get_project("live")["_storage_revision"], before)
        self.assertEqual(sync.call_count, 3)

    def test_partial_write_error_leaves_proofs_revoked(self):
        def fail_after_write(**kwargs):
            self.assert_revoked()
            (self.root / "partial-source.py").write_text("partial mutation", encoding="utf-8")
            raise RuntimeError("commit failed after writing")

        with patch.object(main.real_runner, "write_workspace_file", side_effect=fail_after_write):
            with self.assertRaises(main.HTTPException):
                asyncio.run(main.update_workspace_file("live", main.WorkspaceFileUpdatePayload(path="src/file.py", content="new")))
        self.assertTrue((self.root / "partial-source.py").exists())
        self.assert_revoked()

    def test_failed_revocation_prevents_any_workspace_write(self):
        with self.storage._get_conn() as conn:
            conn.execute("""CREATE TRIGGER fail_project_update BEFORE UPDATE ON projects
                BEGIN SELECT RAISE(ABORT, 'simulated failure'); END""")
        operation = Mock()
        with self.assertRaises(sqlite3.IntegrityError):
            asyncio.run(main._mutate_project_workspace("live", operation, whole_workspace=False))
        operation.assert_not_called()
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["status"], "VERIFIED")
        self.assertEqual(self.storage.get_project("live")["workflow"]["gates"]["gate_3"]["status"], "APPROVED")

    def test_invalid_path_rejected_before_revoking_or_writing(self):
        operation = Mock()
        for path in ("../file.py", "docs/../file.py", ".git/config", "/tmp/file.py"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                asyncio.run(main._mutate_project_workspace("live", operation, affected_path=path, whole_workspace=False))
        operation.assert_not_called()
        self.assertEqual(self.storage.get_project("live")["workflow"]["gates"]["gate_3"]["status"], "APPROVED")

    def test_earlier_runner_snapshot_cannot_restore_proof_after_workspace_write(self):
        stale_project = self.storage.get_project("live")
        stale_task = self.storage.get_single_wbs_task("live", "TSK-01")
        asyncio.run(main._mutate_project_workspace("live", Mock(), whole_workspace=False))
        with self.assertRaises(ProjectRevisionConflict):
            self.storage.save_project(stale_project)
        with self.assertRaises(ProjectRevisionConflict):
            self.storage.upsert_single_wbs_task("live", {**stale_task, "_expected_updated_at": stale_task["updated_at"]})
        self.assert_revoked()

    def test_lock_stays_held_until_workspace_mutation_finishes(self):
        async def scenario():
            started = asyncio.Event()
            finish = asyncio.Event()
            contender_ran = asyncio.Event()

            async def delayed(operation, **kwargs):
                started.set()
                await finish.wait()
                return operation(**kwargs)

            async def contender():
                async with self.orchestrator._get_lock("live"):
                    contender_ran.set()

            with patch("app.main.run_blocking_operation", side_effect=delayed):
                mutation = asyncio.create_task(main._mutate_project_workspace(
                    "live", self.checked_operation(), whole_workspace=False, project_id="live",
                ))
                await started.wait()
                competing = asyncio.create_task(contender())
                await asyncio.sleep(0)
                self.assertFalse(contender_ran.is_set())
                finish.set()
                await mutation
                await competing
                self.assertTrue(contender_ran.is_set())
        asyncio.run(scenario())

    def test_multirepo_pull_revokes_proof_before_sync(self):
        with patch.object(self.orchestrator, "sync_project_multirepo", side_effect=self.checked_operation(1)):
            asyncio.run(main.sync_project_repos("live", main.MultiRepoSyncPayload(action="pull")))
        self.assert_revoked(1)

    def test_multirepo_status_and_push_preserve_proof(self):
        before = self.storage.get_project("live")["_storage_revision"]
        with patch.object(self.orchestrator, "sync_project_multirepo", return_value={}):
            for action in ("status", "push"):
                asyncio.run(main.sync_project_repos("live", main.MultiRepoSyncPayload(action=action)))
                self.assertEqual(self.storage.get_project("live")["_storage_revision"], before)

    def test_repo_split_and_tooling_generation_revoke_system_qa(self):
        for endpoint, method in ((main.split_project_repos, "split_project_into_repos"),
                                 (main.setup_monorepo_tooling_api, "setup_monorepo_tooling")):
            with self.subTest(method=method), patch.object(self.orchestrator, method, side_effect=self.checked_operation()):
                asyncio.run(endpoint("live"))
        self.assert_revoked()

    def test_react_scaffold_uses_revoked_snapshot_before_writing_frontend(self):
        def scaffold(project):
            self.assert_revoked()
            self.assertEqual(project["workflow"]["gates"]["gate_3"]["status"], "PENDING")
            return {"status": "SUCCESS"}

        with patch("app.ui_prototyper.ui_prototyper.scaffold_react_project", side_effect=scaffold):
            result = asyncio.run(main.scaffold_project_react("live"))
        self.assertEqual(result["status"], "SUCCESS")
        self.assert_revoked()

    def test_real_file_write_commit_and_delete_still_work_after_revocation(self):
        runner, workspace = self.make_runner(git=True)
        (workspace / "src" / "module.py").write_text("value = 1\n", encoding="utf-8")
        runner._run_git_checked(str(workspace), ["add", "."])
        runner._run_git_checked(str(workspace), ["commit", "-m", "baseline"])
        result = asyncio.run(main.update_workspace_file("live", main.WorkspaceFileUpdatePayload(
            path="src/module.py", content="value = 2\n", commit_msg="edit source",
        )))
        self.assertTrue(result["git_commit"])
        self.assertEqual((workspace / "src" / "module.py").read_text(encoding="utf-8"), "value = 2\n")
        self.assert_revoked()
        asyncio.run(main.delete_workspace_file_endpoint("live", "src/module.py", "delete source"))
        self.assertFalse((workspace / "src" / "module.py").exists())
        self.assert_revoked()

    def test_real_git_checkout_changes_code_and_keeps_approvals_revoked(self):
        runner, workspace = self.make_runner(git=True)
        source = workspace / "src" / "module.py"
        source.write_text("value = 'main'\n", encoding="utf-8")
        runner._run_git_checked(str(workspace), ["add", "."])
        runner._run_git_checked(str(workspace), ["commit", "-m", "main version"])
        runner._run_git_checked(str(workspace), ["checkout", "-b", "other"])
        source.write_text("value = 'other'\n", encoding="utf-8")
        runner._run_git_checked(str(workspace), ["add", "."])
        runner._run_git_checked(str(workspace), ["commit", "-m", "other version"])
        runner._run_git_checked(str(workspace), ["checkout", "main"])
        result = asyncio.run(main.switch_or_create_git_branch("live", main.GitBranchPayload(branch_name="other")))
        self.assertEqual(result["git"]["current_branch"], "other")
        self.assertEqual(source.read_text(encoding="utf-8"), "value = 'other'\n")
        self.assert_revoked(1)

    def test_git_inspection_and_remote_actions_cannot_bootstrap_workspace_files(self):
        runner, workspace = self.make_runner()
        with patch.object(runner, "init_workspace") as initialize:
            with self.assertRaises(ValueError):
                runner.get_git_status_and_branches("live")
            for action in ("status", "set_remote", "push", "pull"):
                with self.subTest(action=action), self.assertRaises(ValueError):
                    runner.configure_and_sync_remote("live", action=action)
            initialize.assert_not_called()
        self.assertEqual(list(workspace.iterdir()), [workspace / "src"])


if __name__ == "__main__":
    unittest.main()
