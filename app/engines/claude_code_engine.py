import asyncio
import os
import shutil
import subprocess
import time
from typing import Optional

from app.engines.base import BaseComputeEngine, EngineInput, EngineOutput, EngineKind


class ClaudeCodeEngine(BaseComputeEngine):
    """Claude Code CLI Engine (referencing AgentPersona ClaudeCodeEngine)."""

    def __init__(self, binary_path: Optional[str] = None):
        self.binary_path = binary_path or shutil.which("claude") or "claude"

    def engine_kind(self) -> EngineKind:
        return EngineKind.CLAUDE_CODE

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
                engine_used=EngineKind.CLAUDE_CODE.value,
                error="Claude CLI binary not found on system path"
            )

        if input_data.system_context.strip():
            full_prompt = f"{input_data.system_context.strip()}\n\n{input_data.prompt_or_command.strip()}"
        else:
            full_prompt = input_data.prompt_or_command.strip()

        cmd = [self.binary_path, "-p", full_prompt]
        cwd = input_data.working_dir if input_data.working_dir and os.path.isdir(input_data.working_dir) else None

        proc = None
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=cwd,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=float(input_data.timeout_seconds))
            duration_ms = round((time.time() - start_time) * 1000, 1)

            out_text = stdout.decode("utf-8", errors="replace").strip()
            return EngineOutput(
                stdout_content=out_text,
                exit_code=proc.returncode if proc.returncode is not None else 0,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.CLAUDE_CODE.value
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
                engine_used=EngineKind.CLAUDE_CODE.value,
                error=f"Claude CLI execution timed out after {input_data.timeout_seconds}s"
            )
        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.CLAUDE_CODE.value,
                error=f"Claude CLI execution error: {repr(e)}"
            )

    async def execute_workspace_agent(self, mission: "WorkspaceAgentMission") -> "WorkspaceAgentResult":
        """Autonomous tool-using Agent CLI execution directly inside target workspace/worktree via Claude Code."""
        from app.engines.base import WorkspaceAgentResult
        import subprocess
        start_time = time.time()

        if not self.is_available():
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CLAUDE_CODE.value,
                seat_role=mission.seat_role,
                error=f"Claude CLI binary not found at '{self.binary_path}'"
            )

        role_name = "Alex (Senior Polyglot Developer)" if "dev" in mission.seat_role else "Charlie (QA Lead)"
        symbols_text = "\n".join([f"- {s}" for s in mission.symbols_required]) if mission.symbols_required else "N/A"
        leaf_name = mission.module_name.split("/")[-1]
        src_rel = mission.target_source_rel_path or f"src/{mission.module_name}.py"
        test_rel = mission.target_test_rel_path or f"tests/test_{leaf_name}.py"
        test_cmd = mission.test_runner_command or f"python -m unittest tests/test_{leaf_name}.py"

        prompt = f"""You are {role_name}, operating as an autonomous software engineer directly inside the repository at `{mission.workspace_path}`.

### MISSION OBJECTIVE
- Task ID: {mission.task_id}
- Title: {mission.task_title}
- Module: `{mission.module_name}`
- Action: {mission.action_type}
- Tech Stack: {mission.tech_stack}
- Bounded Context: {mission.bounded_context}

### REQUIREMENTS & ACCEPTANCE CRITERIA
{mission.description}
Acceptance Criteria: {mission.acceptance_criteria}

### REQUIRED INTERFACE CONTRACTS & SYMBOLS
{symbols_text}

### AUTONOMOUS EXECUTION INSTRUCTIONS:
1. Use your tools to inspect the repository at `{mission.workspace_path}`.
2. Implement or update the production source code file at `{src_rel}`.
3. Author or update comprehensive unit tests at `{test_rel}`.
4. Execute the unit tests directly in your terminal: `{test_cmd}`.
5. If tests fail, diagnose tracebacks, edit code/tests using your tools, and re-run until ALL tests pass 100%.
6. Ensure no dangerous functions (`eval`, `exec`, `os.system`, `shell=True`) and no credentials are leaked.
7. Finish and report your completed work."""

        cmd = [self.binary_path, "-p", prompt, "--dangerously-skip-permissions"]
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

            src_file = os.path.join(mission.workspace_path, src_rel)
            test_file = os.path.join(mission.workspace_path, test_rel)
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

            if "not logged in" in output_text.lower() or "not logged in" in stderr_text.lower():
                return WorkspaceAgentResult(
                    success=False,
                    task_id=mission.task_id,
                    workspace_path=mission.workspace_path,
                    engine_used=EngineKind.CLAUDE_CODE.value,
                    seat_role=mission.seat_role,
                    duration_ms=duration_ms,
                    error="Claude CLI is not logged in. Please run /login or switch to Antigravity CLI."
                )

            return WorkspaceAgentResult(
                success=bool(has_files and test_passed),
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CLAUDE_CODE.value,
                seat_role=mission.seat_role,
                source_file=src_file if os.path.exists(src_file) else "",
                test_file=test_file if os.path.exists(test_file) else "",
                test_passed=test_passed,
                test_output=test_log or output_text,
                exit_code=proc.returncode if proc.returncode is not None else 0,
                duration_ms=duration_ms,
                stdout_content=output_text,
                self_healed=("traceback" in output_text.lower() or "fix" in output_text.lower()),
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
                engine_used=EngineKind.CLAUDE_CODE.value,
                seat_role=mission.seat_role,
                duration_ms=duration_ms,
                error=f"Claude CLI workspace agent timed out after {mission.timeout_seconds}s"
            )
        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CLAUDE_CODE.value,
                seat_role=mission.seat_role,
                duration_ms=duration_ms,
                error=f"Claude CLI workspace agent error: {repr(e)}"
            )

