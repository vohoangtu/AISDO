from __future__ import annotations
import os
import re
import shutil
import subprocess
from typing import Dict, Any, List, Optional


class GitWorktreeManager:
    """Enterprise Git Worktree Manager: Implements ThinkRail's 'Isolation by Default'

    Enables concurrent agent workers to work in parallel on isolated Git worktrees
    with zero lock contention on the main repository working directory.
    """

    def __init__(self):
        pass

    def _run_git(self, cwd: str, args: List[str], timeout: float = 20.0) -> Tuple_CmdResult:
        try:
            proc = subprocess.run(
                ["git"] + args,
                cwd=cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout
            )
            return Tuple_CmdResult(
                proc.returncode == 0,
                proc.returncode,
                (proc.stdout or "").strip(),
                (proc.stderr or "").strip()
            )
        except Exception as e:
            return Tuple_CmdResult(False, -1, "", str(e))

    def get_worktrees_dir(self, ws_path: str) -> str:
        return os.path.join(ws_path, ".worktrees")

    def ensure_repo_has_initial_commit(self, ws_path: str) -> bool:
        """Verifies repository has at least one commit (required by git worktree add)."""
        res = self._run_git(ws_path, ["rev-parse", "--verify", "HEAD"])
        if res.success:
            return True
        # If no commit exists yet, create an initial commit
        self._run_git(ws_path, ["add", "-A"])
        commit_res = self._run_git(ws_path, ["commit", "--allow-empty", "-m", "chore: initial commit for worktree isolation"])
        return commit_res.success

    def create_worktree(
        self,
        ws_path: str,
        task_id: str,
        base_branch: str = "main"
    ) -> Dict[str, Any]:
        """Creates an isolated git worktree for a specific task.

        Returns {
            'success': bool,
            'worktree_path': str,
            'branch': str,
            'is_worktree': bool,
            'error': str
        }
        """
        git_dir = os.path.join(ws_path, ".git")
        if not os.path.exists(git_dir):
            return {
                "success": True,
                "worktree_path": ws_path,
                "branch": base_branch,
                "is_worktree": False,
                "error": "Workspace is not a Git repository, using main workspace directly."
            }

        self.ensure_repo_has_initial_commit(ws_path)

        safe_id = re.sub(r"[^a-zA-Z0-9_\-]+", "_", task_id).strip("_")
        branch_name = f"task/{safe_id}"
        wt_root = self.get_worktrees_dir(ws_path)
        os.makedirs(wt_root, exist_ok=True)
        wt_path = os.path.join(wt_root, safe_id)

        # If worktree already exists, clean it up first
        if os.path.exists(wt_path):
            self.remove_worktree(ws_path, task_id)

        # Check if branch exists
        branch_check = self._run_git(ws_path, ["rev-parse", "--verify", branch_name])
        if branch_check.success:
            # Recreate from existing branch or reset
            cmd = ["worktree", "add", "-f", "-B", branch_name, wt_path, base_branch]
        else:
            cmd = ["worktree", "add", "-b", branch_name, wt_path, base_branch]

        res = self._run_git(ws_path, cmd)
        if not res.success:
            # Fallback to main workspace if worktree creation failed
            return {
                "success": False,
                "worktree_path": ws_path,
                "branch": base_branch,
                "is_worktree": False,
                "error": f"Failed to create worktree: {res.stderr or res.stdout}"
            }

        return {
            "success": True,
            "worktree_path": wt_path,
            "branch": branch_name,
            "is_worktree": True,
            "error": ""
        }

    def commit_worktree(self, wt_path: str, message: str) -> str:
        """Stages and commits changes in the isolated worktree."""
        self._run_git(wt_path, ["add", "-A"])
        res = self._run_git(wt_path, ["commit", "-m", message])
        sha_res = self._run_git(wt_path, ["rev-parse", "--short", "HEAD"])
        return sha_res.stdout if sha_res.success else "NONE"

    def merge_and_remove_worktree(
        self,
        ws_path: str,
        task_id: str,
        target_branch: str = "main"
    ) -> Dict[str, Any]:
        """Merges the task worktree branch back into the target branch, then prunes the worktree."""
        safe_id = re.sub(r"[^a-zA-Z0-9_\-]+", "_", task_id).strip("_")
        branch_name = f"task/{safe_id}"
        wt_path = os.path.join(self.get_worktrees_dir(ws_path), safe_id)

        # If it wasn't a separate worktree, nothing to merge
        if not os.path.exists(wt_path):
            return {"success": True, "merged": False, "message": "Worktree path does not exist."}

        # 1. Commit any remaining changes in the worktree
        self._run_git(wt_path, ["add", "-A"])
        self._run_git(wt_path, ["commit", "-m", f"chore({task_id}): finalize task changes before merge"])

        # 2. Checkout target branch in main workspace
        self._run_git(ws_path, ["checkout", target_branch])

        # 3. Merge task branch into target branch
        merge_msg = f"merge({safe_id}): integrate {task_id} from isolated worktree"
        merge_res = self._run_git(ws_path, ["merge", "--no-ff", "-m", merge_msg, branch_name])
        merge_success = merge_res.success
        if not merge_success:
            # In case of merge conflict, attempt abort to leave main clean
            self._run_git(ws_path, ["merge", "--abort"])
            return {
                "success": False,
                "merged": False,
                "conflict": True,
                "error": f"Merge conflict while integrating {branch_name} into {target_branch}: {merge_res.stderr or merge_res.stdout}"
            }

        # 4. Remove worktree and delete task branch
        self.remove_worktree(ws_path, task_id)
        self._run_git(ws_path, ["branch", "-D", branch_name])

        head_sha = self._run_git(ws_path, ["rev-parse", "--short", "HEAD"]).stdout
        return {
            "success": True,
            "merged": True,
            "head_sha": head_sha,
            "branch": branch_name
        }

    def remove_worktree(self, ws_path: str, task_id: str) -> bool:
        """Removes a worktree folder and prunes git worktree registry."""
        safe_id = re.sub(r"[^a-zA-Z0-9_\-]+", "_", task_id).strip("_")
        wt_path = os.path.join(self.get_worktrees_dir(ws_path), safe_id)

        res = self._run_git(ws_path, ["worktree", "remove", "--force", wt_path])
        if os.path.exists(wt_path):
            try:
                shutil.rmtree(wt_path, ignore_errors=True)
            except Exception:
                pass

        self._run_git(ws_path, ["worktree", "prune"])
        return res.success

    def list_active_worktrees(self, ws_path: str) -> List[Dict[str, str]]:
        """Lists active worktrees for the repository."""
        res = self._run_git(ws_path, ["worktree", "list", "--porcelain"])
        if not res.success or not res.stdout:
            return []

        worktrees = []
        current: Dict[str, str] = {}
        for line in res.stdout.splitlines():
            line = line.strip()
            if not line:
                if current:
                    worktrees.append(current)
                    current = {}
                continue
            if line.startswith("worktree "):
                current["path"] = line.split("worktree ", 1)[1].strip()
            elif line.startswith("HEAD "):
                current["head"] = line.split("HEAD ", 1)[1].strip()
            elif line.startswith("branch "):
                current["branch"] = line.split("branch ", 1)[1].strip()
        if current:
            worktrees.append(current)

        # Filter out the main root worktree
        return [w for w in worktrees if os.path.abspath(w.get("path", "")) != os.path.abspath(ws_path)]

    def cleanup_all_worktrees(self, ws_path: str) -> int:
        """Safely cleans up all orphan worktrees in .worktrees/ directory."""
        active = self.list_active_worktrees(ws_path)
        count = 0
        for w in active:
            p = w.get("path")
            if p and os.path.exists(p):
                self._run_git(ws_path, ["worktree", "remove", "--force", p])
                shutil.rmtree(p, ignore_errors=True)
                count += 1
        self._run_git(ws_path, ["worktree", "prune"])
        return count


class Tuple_CmdResult:
    def __init__(self, success: bool, returncode: int, stdout: str, stderr: str):
        self.success = success
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


git_worktree_manager = GitWorktreeManager()
