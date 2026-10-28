import os
import shutil
import tempfile
import unittest
import subprocess

from app.worktree_manager import git_worktree_manager


class TestGitWorktreeManager(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="test_worktrees_")
        # Initialize a real git repo
        subprocess.run(["git", "init", "-b", "main"], cwd=self.test_dir, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "Test Fox"], cwd=self.test_dir, check=True)
        subprocess.run(["git", "config", "user.email", "fox@example.com"], cwd=self.test_dir, check=True)

        # Create initial file & commit
        readme = os.path.join(self.test_dir, "README.md")
        with open(readme, "w") as f:
            f.write("# Main Repo\n")
        subprocess.run(["git", "add", "README.md"], cwd=self.test_dir, check=True)
        subprocess.run(["git", "commit", "-m", "chore: initial main commit"], cwd=self.test_dir, check=True)

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_01_create_and_commit_worktree(self):
        """Verifies creating an isolated worktree cuts a separate branch and directory."""
        res = git_worktree_manager.create_worktree(self.test_dir, "TSK-AUTH-01")
        self.assertTrue(res["success"])
        self.assertTrue(res["is_worktree"])
        wt_path = res["worktree_path"]
        self.assertTrue(os.path.exists(wt_path))
        self.assertIn(".worktrees", wt_path)

        # Verify active worktrees list
        active = git_worktree_manager.list_active_worktrees(self.test_dir)
        self.assertEqual(len(active), 1)

        # Make changes inside the worktree
        file_in_wt = os.path.join(wt_path, "auth.py")
        with open(file_in_wt, "w") as f:
            f.write("# Auth Service Implementation\n")

        commit_sha = git_worktree_manager.commit_worktree(wt_path, "feat(auth): initial auth service")
        self.assertNotEqual(commit_sha, "NONE")

        # Verify main workspace still does NOT have auth.py (Isolated!)
        self.assertFalse(os.path.exists(os.path.join(self.test_dir, "auth.py")))

    def test_02_merge_and_remove_worktree(self):
        """Verifies merging worktree integrates commits into main and cleans up worktree."""
        res = git_worktree_manager.create_worktree(self.test_dir, "TSK-PAY-02")
        wt_path = res["worktree_path"]

        file_in_wt = os.path.join(wt_path, "payment.py")
        with open(file_in_wt, "w") as f:
            f.write("# Payment Service\n")
        git_worktree_manager.commit_worktree(wt_path, "feat(pay): add payment service")

        # Merge back to main
        merge_res = git_worktree_manager.merge_and_remove_worktree(self.test_dir, "TSK-PAY-02", target_branch="main")
        self.assertTrue(merge_res["success"])
        self.assertTrue(merge_res["merged"])

        # Main workspace now has payment.py
        self.assertTrue(os.path.exists(os.path.join(self.test_dir, "payment.py")))

        # Worktree folder is removed
        self.assertFalse(os.path.exists(wt_path))

        # Active worktrees is now 0
        active = git_worktree_manager.list_active_worktrees(self.test_dir)
        self.assertEqual(len(active), 0)

    def test_03_parallel_concurrent_worktrees(self):
        """Verifies multiple worktrees can co-exist and commit without lock contention."""
        wt1 = git_worktree_manager.create_worktree(self.test_dir, "TSK-WAVE-A")
        wt2 = git_worktree_manager.create_worktree(self.test_dir, "TSK-WAVE-B")

        self.assertTrue(wt1["success"])
        self.assertTrue(wt2["success"])

        # Write to A
        with open(os.path.join(wt1["worktree_path"], "module_a.py"), "w") as f:
            f.write("# Module A\n")
        sha_a = git_worktree_manager.commit_worktree(wt1["worktree_path"], "feat(a): module a")

        # Write to B
        with open(os.path.join(wt2["worktree_path"], "module_b.py"), "w") as f:
            f.write("# Module B\n")
        sha_b = git_worktree_manager.commit_worktree(wt2["worktree_path"], "feat(b): module b")

        self.assertNotEqual(sha_a, "NONE")
        self.assertNotEqual(sha_b, "NONE")

        # Merge A then B
        m1 = git_worktree_manager.merge_and_remove_worktree(self.test_dir, "TSK-WAVE-A")
        m2 = git_worktree_manager.merge_and_remove_worktree(self.test_dir, "TSK-WAVE-B")

        self.assertTrue(m1["merged"])
        self.assertTrue(m2["merged"])
        self.assertTrue(os.path.exists(os.path.join(self.test_dir, "module_a.py")))
        self.assertTrue(os.path.exists(os.path.join(self.test_dir, "module_b.py")))

    def test_04_cleanup_all_worktrees(self):
        """Verifies bulk cleanup removes any orphaned worktrees."""
        git_worktree_manager.create_worktree(self.test_dir, "ORPHAN-01")
        git_worktree_manager.create_worktree(self.test_dir, "ORPHAN-02")
        self.assertEqual(len(git_worktree_manager.list_active_worktrees(self.test_dir)), 2)

        cleaned = git_worktree_manager.cleanup_all_worktrees(self.test_dir)
        self.assertEqual(cleaned, 2)
        self.assertEqual(len(git_worktree_manager.list_active_worktrees(self.test_dir)), 0)


if __name__ == "__main__":
    unittest.main()
