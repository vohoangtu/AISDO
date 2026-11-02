import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app.real_runner import RealExecutionRunner
from app.worktree_manager import GitWorktreeManager
from app.command_runner import run_bounded_command


class GitCommitEvidenceSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.workspaces = self.root / "workspaces"
        self.workspace = self.workspaces / "project"
        (self.workspace / "src").mkdir(parents=True)
        (self.workspace / "tests").mkdir()
        self.runner = RealExecutionRunner(str(self.workspaces), str(self.root / "releases"))
        self.git(["init", "-b", "main"])
        self.git(["config", "user.name", "Test"])
        self.git(["config", "user.email", "test@example.invalid"])
        self.source = self.workspace / "src" / "module.py"
        self.test_file = self.workspace / "tests" / "test_module.py"
        self.source.write_text("value = 1\n", encoding="utf-8")
        self.test_file.write_text("assert True\n", encoding="utf-8")
        self.git(["add", "."])
        self.git(["commit", "-m", "baseline"])
        self.original_head = self.git(["rev-parse", "HEAD"])

    def git(self, args):
        return self.runner._run_git_checked(str(self.workspace), args)

    def verify(self, commit=None, *paths):
        self.runner._verify_task_artifacts_in_commit(
            str(self.workspace), commit or self.original_head,
            *(paths or ("src/module.py", "tests/test_module.py")),
        )

    def test_failed_commit_cannot_return_previous_head_as_new_evidence(self):
        self.source.write_text("value = 2\n", encoding="utf-8")
        self.git(["config", "user.useConfigOnly", "true"])
        self.git(["config", "--unset", "user.email"])
        with self.assertRaises(RuntimeError):
            self.runner.commit_workspace("project", "must fail without identity")
        self.assertEqual(self.git(["rev-parse", "HEAD"]), self.original_head)
        self.assertNotEqual(self.source.read_text(encoding="utf-8"), "value = 1\n")
        with self.assertRaises(RuntimeError):
            self.verify(self.original_head)

    def test_staging_failure_is_reported_before_any_commit_or_head_lookup(self):
        with patch("app.real_runner.stage_workspace_changes_excluding_secrets", return_value=False), \
             patch.object(self.runner, "_run_git_checked", wraps=self.runner._run_git_checked) as checked:
            with self.assertRaisesRegex(RuntimeError, "safely stage"):
                self.runner.commit_workspace("project", "blocked")
        checked.assert_not_called()

    def test_index_lock_failure_is_not_a_successful_commit(self):
        self.source.write_text("value = 2\n", encoding="utf-8")
        (self.workspace / ".git" / "index.lock").write_text("locked", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            self.runner.commit_workspace("project", "blocked by index lock")
        self.assertEqual(self.git(["rev-parse", "HEAD"]), self.original_head)

    def test_staged_diff_failure_is_not_misreported_as_no_changes(self):
        with patch("app.real_runner.run_bounded_command", return_value=SimpleNamespace(returncode=2)):
            with self.assertRaisesRegex(RuntimeError, "inspect staged"):
                self.runner.commit_workspace("project", "failed diff")

    def test_successful_commit_contains_current_source_and_test_bytes(self):
        self.source.write_text("value = 2\n", encoding="utf-8")
        commit = self.runner.commit_workspace("project", "verified current source")
        self.assertRegex(commit, r"^[0-9a-f]{40}$")
        self.assertNotEqual(commit, self.original_head)
        self.assertEqual(self.git(["show", f"{commit}:src/module.py"]), "value = 2")
        self.verify(commit)

    def test_no_safe_changes_reuses_valid_head_without_committing_sensitive_file(self):
        secret = self.workspace / ".env"
        secret.write_text("SECRET=private-fixture", encoding="utf-8")
        commit = self.runner.commit_workspace("project", "no source change")
        self.assertEqual(commit, self.original_head)
        self.assertNotIn(".env", self.git(["ls-files"]))
        self.assertEqual(secret.read_text(encoding="utf-8"), "SECRET=private-fixture")
        self.verify(commit)

    def test_agent_metadata_is_unstaged_even_when_previously_added(self):
        for directory in ("trajectories", "Checkpoints"):
            target = self.workspace / directory
            target.mkdir()
            (target / "training.jsonl").write_text('private project prompt\n')
        self.git(["add", "."])
        commit = self.runner.commit_workspace("project", "must exclude private training data")
        self.assertEqual(commit, self.original_head)
        self.assertNotIn("training.jsonl", self.git(["ls-files"]))
        self.assertTrue((self.workspace / "trajectories" / "training.jsonl").exists())

    def test_initial_commit_uses_sensitive_path_and_hardlink_filter(self):
        fresh = self.workspaces / "fresh"
        fresh.mkdir(parents=True)
        (fresh / "src").mkdir(parents=True)
        (fresh / ".aws").mkdir()
        (fresh / ".env").write_text("SECRET=private-fixture", encoding="utf-8")
        (fresh / ".aws" / "credentials").write_text("private-fixture", encoding="utf-8")
        origin = self.root / "private-origin"
        origin.write_text("private-fixture", encoding="utf-8")
        os.link(origin, fresh / "src" / "credential_copy.py")
        result = self.runner.init_workspace("fresh", "Fresh", tech_stack="python-fastapi")
        tracked = self.runner._run_git_checked(str(fresh), ["ls-files"])
        self.assertNotIn(".env", tracked)
        self.assertNotIn("credentials", tracked)
        self.assertNotIn("credential_copy", tracked)
        self.assertIn("src/__init__.py", tracked)
        self.assertRegex(result["git_commit"], r"^[0-9a-f]{40}$")
        self.assertTrue((fresh / ".env").exists())
        self.assertTrue((fresh / "src" / "credential_copy.py").exists())

    def test_initial_staging_failure_cannot_claim_initialized_commit(self):
        (self.workspaces / "fresh").mkdir(parents=True)
        with patch("app.real_runner.stage_workspace_changes_excluding_secrets", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "initial workspace"):
                self.runner.init_workspace("fresh", "Fresh", tech_stack="python-fastapi")
        with self.assertRaises(RuntimeError):
            self.runner._verified_git_head(str(self.workspaces / "fresh"))

    def test_current_files_matching_existing_commit_are_accepted(self):
        self.verify()

    def test_new_ignored_source_cannot_be_verified_against_old_head(self):
        (self.workspace / ".gitignore").write_text("src/ignored.py\n", encoding="utf-8")
        (self.workspace / "src" / "ignored.py").write_text("value = 2\n", encoding="utf-8")
        commit = self.runner.commit_workspace("project", "ignored generated file")
        with self.assertRaisesRegex(RuntimeError, "missing or ambiguous"):
            self.verify(commit, "src/ignored.py")

    def test_assume_unchanged_cannot_hide_changed_source_from_commit_proof(self):
        self.git(["update-index", "--assume-unchanged", "src/module.py"])
        self.source.write_text("value = 99\n", encoding="utf-8")
        commit = self.runner.commit_workspace("project", "hidden source edit")
        self.assertEqual(commit, self.original_head)
        with self.assertRaisesRegex(RuntimeError, "differs from"):
            self.verify(commit)

    def test_modified_test_after_commit_invalidates_task_artifact_evidence(self):
        self.test_file.write_text("assert False\n", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "differs from"):
            self.verify()

    def test_symlink_blob_cannot_certify_regular_source_with_same_bytes(self):
        link = self.workspace / "src" / "link.py"
        link.symlink_to("module.py")
        commit = self.runner.commit_workspace("project", "link fixture")
        link.unlink()
        link.write_text("module.py", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "regular file"):
            self.verify(commit, "src/link.py")

    def test_crlf_checkout_matches_git_normalized_blob(self):
        self.git(["config", "core.autocrlf", "true"])
        self.source.write_bytes(b"value = 1\r\n")
        self.test_file.write_bytes(b"assert True\r\n")
        commit = self.runner.commit_workspace("project", "normalized source")
        self.verify(commit)
        self.assertEqual(self.source.read_bytes(), b"value = 1\r\n")

    def manual_save(self):
        with patch.object(self.runner, "run_single_test_file", return_value={"passed": True, "output_log": "OK"}), \
             patch.object(self.runner, "run_sast_and_secret_scan", return_value={"passed": True, "findings": []}):
            return self.runner.save_and_verify_task_code(
                "project", "Project", {"task_id": "TSK-01", "module_name": "module"},
                "value = 2", "assert True",
            )

    def test_manual_verification_records_a_commit_containing_saved_artifacts(self):
        result = self.manual_save()
        self.assertEqual(result["status"], "VERIFIED")
        self.verify(result["git_commit"])
        self.assertEqual(self.git(["show", f"{result['git_commit']}:src/module.py"]), "value = 2")

    def test_manual_verification_cannot_reuse_commit_that_ignored_saved_source(self):
        self.git(["update-index", "--assume-unchanged", "src/module.py"])
        with self.assertRaisesRegex(RuntimeError, "differs from"):
            self.manual_save()

    def test_devops_commit_failure_blocks_manifest_success(self):
        with patch.object(self.runner, "commit_workspace", side_effect=RuntimeError("commit failed")):
            with self.assertRaisesRegex(RuntimeError, "commit failed"):
                self.runner.generate_devops_manifests("project")

    def test_failed_remote_transports_cannot_report_success(self):
        self.git(["remote", "add", "origin", "https://github.com/example/fixture.git"])
        for action in ("push", "pull"):
            def transport_failure(command, **kwargs):
                if action in command:
                    return SimpleNamespace(returncode=128, stdout="", stderr="transport rejected")
                return run_bounded_command(command, **kwargs)

            for subsystem in (False, True):
                with self.subTest(action=action, subsystem=subsystem), \
                     patch("app.real_runner.run_bounded_command", side_effect=transport_failure):
                    with self.assertRaisesRegex(RuntimeError, "transport rejected"):
                        if subsystem:
                            self.runner.sync_subsystem_repo(str(self.workspace), action=action)
                        else:
                            self.runner.configure_and_sync_remote("project", action=action, branch="main")

    def test_worktree_merge_updates_target_branch_and_proves_merged_task_files(self):
        manager = GitWorktreeManager()
        task_id = "TSK-01"
        worktree = manager.create_worktree(str(self.workspace), task_id)
        self.assertTrue(worktree["success"], worktree)
        worktree_path = Path(worktree["worktree_path"])
        (worktree_path / "src" / "module.py").write_text("value = 2\n", encoding="utf-8")
        self.assertNotEqual(manager.commit_worktree(str(worktree_path), "task change"), "NONE")
        merged = manager.merge_and_remove_worktree(str(self.workspace), task_id, "main")
        self.assertTrue(merged["success"], merged)
        self.assertEqual(self.git(["symbolic-ref", "--quiet", "HEAD"]), "refs/heads/main")
        self.assertEqual(self.git(["rev-parse", "refs/heads/main"]), self.git(["rev-parse", "HEAD"]))
        self.verify(merged["head_sha"])


if __name__ == "__main__":
    unittest.main()
