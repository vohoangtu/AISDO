import asyncio
import json
import os
import shutil
import subprocess
import time
from typing import Optional

from app.engines.base import BaseComputeEngine, EngineInput, EngineOutput, EngineKind


def resolve_agy_binary(override_path: Optional[str] = None) -> str:
    if override_path and override_path.strip():
        if os.path.exists(override_path.strip()):
            return override_path.strip()

    env_bin = os.getenv("ANTIGRAVITY_BIN") or os.getenv("AGY_BIN")
    if env_bin and os.path.exists(env_bin.strip()):
        return env_bin.strip()

    found = shutil.which("agy")
    if found:
        return found

    # Windows candidate
    local_app_data = os.getenv("LOCALAPPDATA") or os.path.expanduser("~/AppData/Local")
    win_cand = os.path.join(local_app_data, "agy", "bin", "agy.EXE")
    if os.path.exists(win_cand):
        return win_cand

    # Linux/Mac candidate
    home = os.path.expanduser("~")
    unix_cand = os.path.join(home, ".local", "bin", "agy")
    if os.path.exists(unix_cand):
        return unix_cand

    return "agy"


class AntigravityEngine(BaseComputeEngine):
    """Native Antigravity Engine (referencing AgentPersona AntigravityEngine).
    Executes agy CLI with NDJSON stream parsing for zero-external-dependency local AI.
    """

    def __init__(self, binary_path: Optional[str] = None, default_model: Optional[str] = None):
        self.binary_path = resolve_agy_binary(binary_path)
        self.default_model = default_model

    def engine_kind(self) -> EngineKind:
        return EngineKind.ANTIGRAVITY

    def is_available(self) -> bool:
        if os.path.exists(self.binary_path):
            return True
        return shutil.which(self.binary_path) is not None

    async def execute(self, input_data: EngineInput) -> EngineOutput:
        start_time = time.time()
        resolved_bin = self.binary_path
        if not self.is_available():
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=0,
                engine_used=EngineKind.ANTIGRAVITY.value,
                error=f"Antigravity CLI (agy) not found at '{resolved_bin}'"
            )

        # Merge system_context and prompt_or_command following AgentPersona
        if input_data.system_context.strip():
            full_prompt = f"[INSTRUCTION]\n{input_data.system_context.strip()}\n\n[USER INPUT]\n{input_data.prompt_or_command.strip()}"
        else:
            full_prompt = input_data.prompt_or_command.strip()

        cmd = [
            resolved_bin,
            "-p", full_prompt,
            "--output-format", "text",
            "--dangerously-skip-permissions",
            "--disable-slash-commands"
        ]
        target_model = (input_data.model or self.default_model or "").strip()
        if not target_model or target_model == "auto":
            target_model = "gemini-3.8-flash-low"
        cmd.extend(["--model", target_model])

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
            output_text = stdout_bytes.decode("utf-8", errors="replace").strip()
            stderr_text = stderr_bytes.decode("utf-8", errors="replace").strip()
            err_msg = stderr_text if proc.returncode != 0 and not output_text else None

            return EngineOutput(
                stdout_content=output_text,
                exit_code=proc.returncode if proc.returncode is not None else 0,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.ANTIGRAVITY.value,
                model_used=target_model or "agy-default",
                error=err_msg
            )

        except asyncio.TimeoutError:
            try:
                proc.kill()
            except Exception:
                pass
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.ANTIGRAVITY.value,
                error=f"Antigravity CLI execution timed out after {input_data.timeout_seconds}s"
            )
        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.ANTIGRAVITY.value,
                error=f"Antigravity CLI error: {repr(e)}"
            )

    async def execute_workspace_agent(self, mission: "WorkspaceAgentMission") -> "WorkspaceAgentResult":
        """Autonomous tool-using Agent CLI execution directly inside target workspace/worktree."""
        from app.engines.base import WorkspaceAgentResult
        start_time = time.time()
        resolved_bin = self.binary_path

        if not self.is_available():
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.ANTIGRAVITY.value,
                seat_role=mission.seat_role,
                error=f"Antigravity CLI (agy) not found at '{resolved_bin}'"
            )

        role_name = "Alex (Senior Polyglot Developer)" if "dev" in mission.seat_role else "Charlie (QA Lead)"
        symbols_text = "\n".join([f"- {s}" for s in mission.symbols_required]) if mission.symbols_required else "N/A"
        leaf_name = mission.module_name.split("/")[-1]
        test_cmd = mission.test_runner_command or f"python -m unittest tests/test_{leaf_name}.py"

        src_rel = mission.target_source_rel_path or f"src/{mission.module_name}.py"
        test_rel = mission.target_test_rel_path or f"tests/test_{leaf_name}.py"

        autonomous_prompt = f"""You are {role_name}, operating as an autonomous tool-using software engineer directly inside the repository at `{mission.workspace_path}`.

### MISSION OBJECTIVE
- Task ID: {mission.task_id}
- Title: {mission.task_title}
- Module: `{mission.module_name}`
- Action: {mission.action_type}
- Tech Stack: {mission.tech_stack}
- Bounded Context: {mission.bounded_context}
- Dependencies: {mission.depends_on or 'None'}

### REQUIREMENTS & ACCEPTANCE CRITERIA
{mission.description}
Acceptance Criteria: {mission.acceptance_criteria}

### REQUIRED INTERFACE CONTRACTS & SYMBOLS
{symbols_text}

{f"### EXTRA CONTEXT & REUSABLE MEMORY\n{mission.extra_context}" if mission.extra_context else ""}

### AUTONOMOUS WORKSPACE INSTRUCTIONS:
1. Examine the repository files, structure, and dependencies in `{mission.workspace_path}` using your tools.
2. Implement or update the production source code file for `{mission.module_name}` at `{src_rel}`.
3. Author or update comprehensive unit tests at `{test_rel}` covering happy path, validation boundaries, and edge cases.
4. Execute the unit tests directly in your terminal using: `{test_cmd}`.
5. If tests fail, analyze the error traceback, inspect the code, make the necessary edits using your file tools, and re-run until ALL tests pass 100%.
6. Verify no dangerous functions (`eval`, `exec`, `os.system`, `shell=True`) and no hardcoded secret keys are present.
7. Finish and report your completed implementation."""

        cmd = [
            resolved_bin,
            "-p", autonomous_prompt,
            "--dangerously-skip-permissions",
            "--mode", "accept-edits"
        ]
        target_model = (mission.model or self.default_model or "").strip()
        if not target_model or target_model == "auto":
            target_model = "gemini-3.8-flash-low"
        cmd.extend(["--model", target_model])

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
            output_text = stdout_bytes.decode("utf-8", errors="replace").strip()
            stderr_text = stderr_bytes.decode("utf-8", errors="replace").strip()

            # Determine expected files on disk
            src_file = os.path.join(mission.workspace_path, src_rel)
            test_file = os.path.join(mission.workspace_path, test_rel)

            # Check if files exist and run independent test verification
            has_files = os.path.exists(src_file) or os.path.exists(test_file)
            test_passed = False
            test_log = ""
            if os.path.exists(test_file):
                try:
                    test_env = os.environ.copy()
                    test_env["PYTHONPATH"] = mission.workspace_path
                    test_proc = subprocess.run(
                        test_cmd,
                        shell=True,
                        cwd=mission.workspace_path,
                        env=test_env,
                        capture_output=True,
                        text=True,
                        timeout=30
                    )
                    test_passed = (test_proc.returncode == 0)
                    test_log = test_proc.stdout + "\n" + test_proc.stderr
                except Exception as te:
                    test_log = str(te)

            self_healed = ("self-heal" in output_text.lower() or "traceback" in output_text.lower() or "fix" in output_text.lower())

            return WorkspaceAgentResult(
                success=bool(has_files and test_passed),
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.ANTIGRAVITY.value,
                seat_role=mission.seat_role,
                source_file=src_file if os.path.exists(src_file) else "",
                test_file=test_file if os.path.exists(test_file) else "",
                test_passed=test_passed,
                test_output=test_log or output_text,
                exit_code=proc.returncode if proc.returncode is not None else 0,
                duration_ms=duration_ms,
                stdout_content=output_text,
                self_healed=self_healed,
                error=stderr_text if proc.returncode != 0 and not has_files else None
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
                engine_used=EngineKind.ANTIGRAVITY.value,
                seat_role=mission.seat_role,
                duration_ms=duration_ms,
                error=f"Antigravity workspace agent timed out after {mission.timeout_seconds}s"
            )
        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.ANTIGRAVITY.value,
                seat_role=mission.seat_role,
                duration_ms=duration_ms,
                error=f"Antigravity workspace agent error: {repr(e)}"
            )

