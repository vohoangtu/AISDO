import asyncio
import os
import shutil
import subprocess
import time
from typing import Optional

from app.engines.base import BaseComputeEngine, EngineInput, EngineOutput, EngineKind, WorkspaceAgentMission, WorkspaceAgentResult


def resolve_codex_binary(override_path: Optional[str] = None) -> str:
    if override_path and override_path.strip() and os.path.exists(override_path.strip()):
        return override_path.strip()
    env_bin = os.getenv("CODEX_BIN")
    if env_bin and os.path.exists(env_bin.strip()):
        return env_bin.strip()
    cand = os.path.expanduser("~/.local/share/mise/installs/codex/latest/bin/codex")
    if os.path.exists(cand):
        return cand
    found = shutil.which("codex")
    if found:
        return found
    return "codex"


class CodexEngine(BaseComputeEngine):
    """OpenAI Codex CLI Engine for autonomous code synthesis and terminal execution."""

    def __init__(self, binary_path: Optional[str] = None, default_model: Optional[str] = None):
        self.binary_path = resolve_codex_binary(binary_path)
        self.default_model = default_model or "o3-mini"

    def engine_kind(self) -> EngineKind:
        return EngineKind.CODEX

    def is_available(self) -> bool:
        if os.path.exists(self.binary_path):
            return True
        return shutil.which(self.binary_path) is not None

    async def execute(self, input_data: EngineInput) -> EngineOutput:
        start_time = time.time()
        if not self.is_available():
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=0,
                engine_used=EngineKind.CODEX.value,
                error="Codex CLI binary not found on system path"
            )

        auth_file = os.path.expanduser("~/.codex/auth.json")
        has_auth = os.path.exists(auth_file) or bool(os.getenv("OPENAI_API_KEY")) or bool(os.getenv("CODEX_API_KEY"))
        if not has_auth:
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=0,
                engine_used=EngineKind.CODEX.value,
                error="Codex CLI is unauthenticated (no ~/.codex/auth.json or OPENAI_API_KEY)."
            )

        full_prompt = f"{input_data.system_context.strip()}\n\n{input_data.prompt_or_command.strip()}".strip()
        cmd = [self.binary_path, "exec", "--dangerously-bypass-approvals-and-sandbox", "--skip-git-repo-check", full_prompt]
        cwd = input_data.working_dir if input_data.working_dir and os.path.isdir(input_data.working_dir) else None

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=cwd,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                proc.communicate(),
                timeout=float(input_data.timeout_seconds)
            )
            duration_ms = round((time.time() - start_time) * 1000, 1)
            out_text = stdout_bytes.decode("utf-8", errors="replace").strip()
            err_text = stderr_bytes.decode("utf-8", errors="replace").strip()

            return EngineOutput(
                stdout_content=out_text,
                exit_code=proc.returncode if proc.returncode is not None else 0,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.CODEX.value,
                model_used=self.default_model,
                error=err_text if proc.returncode != 0 and not out_text else None
            )
        except asyncio.TimeoutError:
            try:
                proc.kill()
                await proc.wait()
            except Exception:
                pass
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.CODEX.value,
                error=f"Codex execution timed out after {input_data.timeout_seconds}s"
            )
        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.CODEX.value,
                error=f"Codex execution error: {repr(e)}"
            )

    async def execute_workspace_agent(self, mission: WorkspaceAgentMission) -> WorkspaceAgentResult:
        """Autonomous Agent CLI mission executed directly in workspace via Codex CLI."""
        start_time = time.time()
        if not self.is_available():
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CODEX.value,
                seat_role=mission.seat_role,
                error=f"Codex CLI binary not found at '{self.binary_path}'"
            )

        auth_file = os.path.expanduser("~/.codex/auth.json")
        has_auth = os.path.exists(auth_file) or bool(os.getenv("OPENAI_API_KEY")) or bool(os.getenv("CODEX_API_KEY"))
        if not has_auth:
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CODEX.value,
                seat_role=mission.seat_role,
                error="Codex CLI is unauthenticated (no ~/.codex/auth.json or OPENAI_API_KEY)."
            )

        leaf_name = mission.module_name.split("/")[-1]
        src_rel = mission.target_source_rel_path or f"src/{mission.module_name}.py"
        test_rel = mission.target_test_rel_path or f"tests/test_{leaf_name}.py"
        test_cmd = mission.test_runner_command or f"python -m unittest tests/test_{leaf_name}.py"

        prompt = f"""You are operating as an autonomous software engineer in `{mission.workspace_path}`.
Task: {mission.task_id} - {mission.task_title}
Module: {mission.module_name}
Requirements: {mission.description}
Acceptance Criteria: {mission.acceptance_criteria}

Instructions:
1. Implement `{src_rel}` and `{test_rel}`.
2. Run `{test_cmd}`.
3. Fix any failures until all tests pass 100%."""

        cmd = [
            self.binary_path,
            "exec",
            "--dangerously-bypass-approvals-and-sandbox",
            "--skip-git-repo-check",
            "-C", mission.workspace_path,
            prompt
        ]
        cwd = mission.workspace_path if os.path.isdir(mission.workspace_path) else None

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=cwd,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                proc.communicate(),
                timeout=float(mission.timeout_seconds)
            )
            duration_ms = round((time.time() - start_time) * 1000, 1)
            out_text = stdout_bytes.decode("utf-8", errors="replace").strip()
            err_text = stderr_bytes.decode("utf-8", errors="replace").strip()

            src_file = os.path.join(mission.workspace_path, src_rel)
            test_file = os.path.join(mission.workspace_path, test_rel)
            has_files = os.path.exists(src_file) or os.path.exists(test_file)

            test_passed = False
            test_log = ""
            if os.path.exists(test_file):
                try:
                    test_env = os.environ.copy()
                    test_env["PYTHONPATH"] = mission.workspace_path
                    tp = subprocess.run(test_cmd, shell=True, cwd=mission.workspace_path, env=test_env, capture_output=True, text=True, timeout=30)
                    test_passed = (tp.returncode == 0)
                    test_log = tp.stdout + "\n" + tp.stderr
                except Exception as ex:
                    test_log = str(ex)

            if "401 unauthorized" in err_text.lower() or "401 unauthorized" in out_text.lower():
                return WorkspaceAgentResult(
                    success=False,
                    task_id=mission.task_id,
                    workspace_path=mission.workspace_path,
                    engine_used=EngineKind.CODEX.value,
                    seat_role=mission.seat_role,
                    duration_ms=duration_ms,
                    error="Codex CLI is unauthenticated (401 Unauthorized)."
                )

            return WorkspaceAgentResult(
                success=bool(has_files and test_passed),
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CODEX.value,
                seat_role=mission.seat_role,
                source_file=src_file if os.path.exists(src_file) else "",
                test_file=test_file if os.path.exists(test_file) else "",
                test_passed=test_passed,
                test_output=test_log or out_text,
                exit_code=proc.returncode if proc.returncode is not None else 0,
                duration_ms=duration_ms,
                stdout_content=out_text,
                self_healed=("traceback" in out_text.lower() or "fix" in out_text.lower()),
                error=err_text if proc.returncode != 0 and not has_files else None
            )
        except asyncio.TimeoutError:
            try:
                proc.kill()
                await proc.wait()
            except Exception:
                pass
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CODEX.value,
                seat_role=mission.seat_role,
                duration_ms=duration_ms,
                error=f"Codex workspace agent timed out after {mission.timeout_seconds}s"
            )
        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CODEX.value,
                seat_role=mission.seat_role,
                duration_ms=duration_ms,
                error=f"Codex workspace agent error: {repr(e)}"
            )
