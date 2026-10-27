import asyncio
import os
import shutil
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
