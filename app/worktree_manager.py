from __future__ import annotations
import hashlib
from functools import wraps
import os
import re
from typing import Dict, Any, List, Optional
from app.git_security import safe_git_command, safe_git_environment, stage_workspace_changes_excluding_secrets
from app.command_runner import run_bounded_command


def _serialized_git_mutation(method):
    """Serialize Git metadata mutations with the runner's shared repository lock."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        # Import lazily to avoid the real_runner -> worktree_manager import cycle.
        from app.real_runner import _GIT_LOCK
        with _GIT_LOCK:
            return method(self, *args, **kwargs)
    return wrapped


class GitWorktreeManager:
    """Enterprise Git Worktree Manager: Implements ThinkRail's 'Isolation by Default'

    Enables concurrent agent workers to work in parallel on isolated Git worktrees
    with zero lock contention on the main repository working directory.
    """

    def __init__(self):
        pass

    def _run_git(self, cwd: str, args: List[str], timeout: float = 20.0) -> Tuple_CmdResult:
        try:
            from app.real_runner import _GIT_LOCK
            with _GIT_LOCK:
                proc = run_bounded_command(
                    safe_git_command(args, cwd),
                    cwd=cwd,
                    env=safe_git_environment(),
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
            return Tuple_CmdResult(False, -1, "", type(e).__name__)

    def get_worktrees_dir(self, ws_path: str) -> str:
        return os.path.join(ws_path, ".worktrees")

    @staticmethod
    def _task_key(task_id: str) -> str:
        """Return a filesystem-safe, collision-resistant key for one task ID."""
        if not isinstance(task_id, str) or not task_id or len(task_id) > 128 or "\x00" in task_id:
            raise ValueError("Task ID must be a non-empty string of at most 128 characters")
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", task_id).strip("_-").lower() or "task"
        slug = slug[:72].rstrip("_-") or "task"
        digest = hashlib.sha256(task_id.encode("utf-8")).hexdigest()[:12]
        return f"{slug}-{digest}"

    def _local_branch_ref(self, ws_path: str, branch_name: str) -> Optional[str]:
        """Return an explicit local branch ref after validating its short name."""
        if (not isinstance(branch_name, str)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,254}", branch_name)):
            return None
        checked = self._run_git(ws_path, ["check-ref-format", "--branch", branch_name])
        if not checked.success:
            return None
        ref = f"refs/heads/{branch_name}"
        exists = self._run_git(ws_path, ["show-ref", "--verify", "--quiet", ref])
        return ref if exists.success else None

    def _safe_worktree_path(self, ws_path: str, task_id: str) -> str:
        workspace_root = os.path.realpath(ws_path)
        worktrees_root = self.get_worktrees_dir(workspace_root)
        if (os.path.islink(worktrees_root)
                or os.path.commonpath((workspace_root, os.path.realpath(worktrees_root))) != workspace_root):
            raise ValueError("Worktree directory must stay inside the workspace")
        safe_id = self._task_key(task_id)
        target = os.path.join(worktrees_root, safe_id)
        if (os.path.islink(target)
                or os.path.commonpath((os.path.realpath(worktrees_root), os.path.realpath(target))) != os.path.realpath(worktrees_root)):
            raise ValueError("Task worktree path must stay inside the worktrees directory")
        return target

    def _is_registered_worktree(self, repo_path: str, worktree_path: str) -> bool:
        """Require Git's administrative registry to identify the exact worktree."""
        if os.path.islink(worktree_path) or not os.path.isdir(worktree_path):
            return False
        expected = os.path.normcase(os.path.abspath(worktree_path))
        result = self._run_git(repo_path, ["worktree", "list", "--porcelain", "-z"])
        if not result.success:
            return False
        for field in result.stdout.split("\0"):
            if not field.startswith("worktree "):
                continue
            registered = field[len("worktree "):]
            if os.path.normcase(os.path.abspath(registered)) == expected:
                return True
        return False

    def _ensure_worktrees_root(self, ws_path: str) -> str:
        workspace_root = os.path.abspath(ws_path)
        if os.path.realpath(workspace_root) != workspace_root:
            raise ValueError("Workspace root must not traverse symlinks")
        worktrees_root = os.path.join(workspace_root, ".worktrees")
        if os.open in getattr(os, "supports_dir_fd", set()) and hasattr(os, "O_DIRECTORY"):
            flags = os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0)
            root_fd = os.open(workspace_root, flags)
            try:
                try:
                    worktrees_fd = os.open(".worktrees", flags, dir_fd=root_fd)
                except FileNotFoundError:
                    try:
                        os.mkdir(".worktrees", 0o700, dir_fd=root_fd)
                    except FileExistsError:
                        pass
                    worktrees_fd = os.open(".worktrees", flags, dir_fd=root_fd)
                os.close(worktrees_fd)
            finally:
                os.close(root_fd)
        else:
            if os.path.islink(worktrees_root):
                raise ValueError("Worktree directory must not be a symlink")
            os.makedirs(worktrees_root, exist_ok=True)
            if os.path.realpath(worktrees_root) != worktrees_root:
                raise ValueError("Worktree directory must not traverse symlinks")
        return worktrees_root

    @_serialized_git_mutation
    def ensure_repo_has_initial_commit(self, ws_path: str) -> bool:
        """Verifies repository has at least one commit (required by git worktree add)."""
        res = self._run_git(ws_path, ["rev-parse", "--verify", "HEAD"])
        if res.success:
            return True
        # If no commit exists yet, create an initial commit
        if not stage_workspace_changes_excluding_secrets(ws_path):
            return False
        commit_res = self._run_git(ws_path, ["commit", "--allow-empty", "-m", "chore: initial commit for worktree isolation"])
        return commit_res.success

    @_serialized_git_mutation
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
        if os.path.islink(git_dir):
            return {
                "success": False,
                "worktree_path": ws_path,
                "branch": base_branch,
                "is_worktree": False,
                "error": "Workspace Git metadata must not be a symlink."
            }
        if not os.path.exists(git_dir):
            return {
                "success": False,
                "worktree_path": ws_path,
                "branch": base_branch,
                "is_worktree": False,
                "error": "Workspace is not a Git repository; isolated task execution is unavailable."
            }

        if not self.ensure_repo_has_initial_commit(ws_path):
            return {
                "success": False,
                "worktree_path": ws_path,
                "branch": base_branch,
                "is_worktree": False,
                "error": "Could not safely create the repository's initial commit.",
            }

        base_ref = self._local_branch_ref(ws_path, base_branch)
        if base_ref is None:
            return {
                "success": False,
                "worktree_path": ws_path,
                "branch": base_branch,
                "is_worktree": False,
                "error": "Base branch must be a valid existing local branch.",
            }

        try:
            safe_id = self._task_key(task_id)
        except ValueError as exc:
            return {
                "success": False,
                "worktree_path": ws_path,
                "branch": base_branch,
                "is_worktree": False,
                "error": str(exc),
            }
        branch_name = f"task/{safe_id}"
        wt_root = self._ensure_worktrees_root(ws_path)
        wt_path = self._safe_worktree_path(ws_path, task_id)

        # Preserve any prior workspace state instead of force-removing it.
        if os.path.exists(wt_path):
            return {
                "success": False,
                "worktree_path": ws_path,
                "branch": branch_name,
                "is_worktree": False,
                "error": "A task worktree already exists; inspect or clean it before retrying.",
            }

        # Check if branch exists
        task_branch_ref = self._local_branch_ref(ws_path, branch_name)
        if task_branch_ref is not None:
            ancestry = self._run_git(
                ws_path, ["merge-base", "--is-ancestor", task_branch_ref, base_ref]
            )
            if not ancestry.success:
                return {
                    "success": False,
                    "worktree_path": ws_path,
                    "branch": branch_name,
                    "is_worktree": False,
                    "error": "An existing task branch contains commits not present on the base branch; refusing to reset it.",
                }
            # Recreate from existing branch or reset
            cmd = ["worktree", "add", "-f", "-B", branch_name, wt_path, base_ref]
        else:
            cmd = ["worktree", "add", "-b", branch_name, wt_path, base_ref]

        res = self._run_git(ws_path, cmd)
        if not res.success:
            # Callers must stop; never treat a failed isolation setup as usable.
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

    @_serialized_git_mutation
    def commit_worktree(self, wt_path: str, message: str) -> str:
        """Stages and commits changes in the isolated worktree."""
        candidate = os.path.abspath(wt_path)
        managed_root = os.path.dirname(candidate)
        workspace_root = os.path.dirname(managed_root)
        if (
            os.path.basename(managed_root) != ".worktrees"
            or os.path.islink(managed_root)
            or os.path.realpath(managed_root) != managed_root
            or os.path.realpath(workspace_root) != workspace_root
            or os.path.realpath(candidate) != candidate
            or not self._is_registered_worktree(candidate, candidate)
        ):
            return "NONE"
        if not stage_workspace_changes_excluding_secrets(candidate):
            return "NONE"
        staged_diff = self._run_git(candidate, ["diff", "--cached", "--quiet"])
        if staged_diff.returncode == 1:
            res = self._run_git(candidate, ["commit", "-m", message])
            if not res.success:
                return "NONE"
        elif staged_diff.returncode != 0:
            return "NONE"
        sha_res = self._run_git(candidate, ["rev-parse", "--short", "HEAD"])
        return sha_res.stdout if sha_res.success and sha_res.stdout else "NONE"

    @_serialized_git_mutation
    def merge_and_remove_worktree(
        self,
        ws_path: str,
        task_id: str,
        target_branch: str = "main"
    ) -> Dict[str, Any]:
        """Merges the task worktree branch back into the target branch, then prunes the worktree."""
        try:
            safe_id = self._task_key(task_id)
        except ValueError as exc:
            return {"success": False, "merged": False, "error": str(exc)}
        branch_name = f"task/{safe_id}"
        try:
            wt_path = self._safe_worktree_path(ws_path, task_id)
        except ValueError as exc:
            return {"success": False, "merged": False, "error": str(exc)}

        # If it wasn't a separate worktree, nothing to merge
        if not os.path.exists(wt_path):
            return {"success": True, "merged": False, "message": "Worktree path does not exist."}
        if not self._is_registered_worktree(ws_path, wt_path):
            return {
                "success": False,
                "merged": False,
                "error": "The task path is not registered as a Git worktree; refusing to merge it.",
            }

        # 1. Commit any remaining changes in the worktree
        commit_sha = self.commit_worktree(
            wt_path, f"chore({safe_id}): finalize task changes before merge"
        )
        if commit_sha == "NONE":
            return {
                "success": False,
                "merged": False,
                "error": "Could not safely commit changes from the task worktree.",
            }

        # 2. Checkout target branch in main workspace
        target_ref = self._local_branch_ref(ws_path, target_branch)
        if target_ref is None:
            return {"success": False, "merged": False, "error": "Target branch name is invalid."}
        # Checking out refs/heads/<name> detaches HEAD. Use the validated local
        # branch name so the merge actually advances that branch for the next
        # task worktree, with remote guessing and path checkout disabled.
        checkout = self._run_git(ws_path, ["checkout", "--no-guess", target_branch, "--"])
        if not checkout.success:
            return {
                "success": False,
                "merged": False,
                "error": f"Could not checkout target branch {target_branch}.",
            }
        active = self._run_git(ws_path, ["symbolic-ref", "--quiet", "HEAD"])
        if not active.success or active.stdout != target_ref:
            return {"success": False, "merged": False, "error": "Target branch checkout left HEAD detached or on another branch."}

        # 3. Merge task branch into target branch
        merge_msg = f"merge({safe_id}): integrate {task_id} from isolated worktree"
        merge_res = self._run_git(
            ws_path, ["merge", "--no-ff", "-m", merge_msg, f"refs/heads/{branch_name}"]
        )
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
        removed = self.remove_worktree(ws_path, task_id)
        branch_deleted = self._run_git(ws_path, ["branch", "-D", branch_name])

        head = self._run_git(ws_path, ["rev-parse", "--short", "HEAD"])
        if not head.success or not head.stdout:
            return {"success": False, "merged": True, "error": "Merge completed but HEAD could not be verified."}
        return {
            "success": True,
            "merged": True,
            "head_sha": head.stdout,
            "branch": branch_name,
            "worktree_removed": removed,
            "branch_deleted": branch_deleted.success,
        }

    @_serialized_git_mutation
    def remove_worktree(self, ws_path: str, task_id: str) -> bool:
        """Removes a worktree folder and prunes git worktree registry."""
        try:
            wt_path = self._safe_worktree_path(ws_path, task_id)
        except ValueError:
            return False

        if not self._is_registered_worktree(ws_path, wt_path):
            return False

        res = self._run_git(ws_path, ["worktree", "remove", "--force", wt_path])
        if res.success:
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

    @_serialized_git_mutation
    def cleanup_all_worktrees(self, ws_path: str) -> int:
        """Safely cleans up all orphan worktrees in .worktrees/ directory."""
        workspace_root = os.path.realpath(ws_path)
        try:
            managed_root = self._safe_worktree_path(workspace_root, "__root__")
            managed_root = os.path.dirname(managed_root)
        except (OSError, ValueError):
            return 0
        managed_root = os.path.realpath(managed_root)
        if os.path.islink(os.path.join(workspace_root, ".worktrees")):
            return 0

        active = self.list_active_worktrees(ws_path)
        count = 0
        for w in active:
            candidate = w.get("path")
            if not candidate:
                continue
            absolute_candidate = os.path.abspath(candidate)
            if os.path.islink(absolute_candidate):
                continue
            try:
                real_candidate = os.path.realpath(absolute_candidate)
                if os.path.commonpath((managed_root, real_candidate)) != managed_root:
                    continue
                if os.path.dirname(real_candidate) != managed_root:
                    continue
            except ValueError:
                continue
            if not os.path.exists(real_candidate):
                continue
            removed = self._run_git(ws_path, ["worktree", "remove", "--force", real_candidate])
            if removed.success:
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
