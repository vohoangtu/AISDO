import asyncio
import json
import os
import shutil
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

        cmd = [resolved_bin, "-p", full_prompt, "--output-format", "stream-json", "--dangerously-skip-permissions"]
        target_model = (input_data.model or self.default_model or "").strip()
        if not target_model or target_model == "auto":
            target_model = "gemini-3.8-flash-high"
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

            accumulated_text = ""
            final_response = ""
            stderr_text = ""

            async def read_stream():
                nonlocal accumulated_text, final_response
                while True:
                    line = await proc.stdout.readline()
                    if not line:
                        break
                    line_str = line.decode("utf-8", errors="replace").strip()
                    if not line_str:
                        continue
                    try:
                        event = json.loads(line_str)
                        evt = event.get("event")
                        if evt == "step_update":
                            step = event.get("step_update", {})
                            delta = step.get("text_delta", "")
                            if delta:
                                accumulated_text += delta
                        elif evt == "result":
                            res = event.get("result", {})
                            if res.get("response"):
                                final_response = res.get("response")
                    except Exception:
                        accumulated_text += line_str + "\n"

            async def read_stderr():
                nonlocal stderr_text
                while True:
                    line = await proc.stderr.readline()
                    if not line:
                        break
                    stderr_text += line.decode("utf-8", errors="replace")

            await asyncio.wait_for(
                asyncio.gather(read_stream(), read_stderr()),
                timeout=float(input_data.timeout_seconds)
            )
            await proc.wait()

            duration_ms = round((time.time() - start_time) * 1000, 1)
            output_text = final_response.strip() or accumulated_text.strip()
            err_msg = stderr_text.strip() if proc.returncode != 0 and not output_text else None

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
