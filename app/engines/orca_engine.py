import asyncio
from app.async_work import run_blocking_operation
import os
import time
from typing import Optional

from app.engines.base import BaseComputeEngine, EngineInput, EngineOutput, EngineKind, WorkspaceAgentMission, WorkspaceAgentResult, split_test_command
from app.process_env import agent_process_environment
from app.engines.process_runner import run_bounded_process
from app.system_binaries import find_trusted_agent_executable, is_trusted_agent_executable


def resolve_orca_binary(override_path: Optional[str] = None) -> str:
    if override_path and is_trusted_agent_executable(override_path.strip()):
        return os.path.realpath(override_path.strip())
    env_bin = os.getenv("ORCA_BIN")
    if env_bin and is_trusted_agent_executable(env_bin.strip()):
        return os.path.realpath(env_bin.strip())
    found = find_trusted_agent_executable("orca")
    if found:
        return found
    cand = "/home/vohoangtu/.config/orca/linux-orca-cli-shim/orca"
    if is_trusted_agent_executable(cand):
        return os.path.realpath(cand)
    return "orca"


class OrcaEngine(BaseComputeEngine):
    """Orca CLI Engine for autonomous worktree coordination and execution."""

    def __init__(self, binary_path: Optional[str] = None):
        self.binary_path = resolve_orca_binary(binary_path)

    def engine_kind(self) -> EngineKind:
        return EngineKind.ORCA

    def is_available(self) -> bool:
        return is_trusted_agent_executable(self.binary_path)

    async def execute(self, input_data: EngineInput) -> EngineOutput:
        start_time = time.time()
        if not self.is_available():
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=0,
                engine_used=EngineKind.ORCA.value,
                error="Orca CLI binary not found on system path"
            )

        cmd = [self.binary_path, "status"]
        try:
            return_code, stdout_bytes, stderr_bytes = await run_bounded_process(
                cmd,
                cwd=input_data.working_dir if input_data.working_dir and os.path.isdir(input_data.working_dir) else None,
                env=agent_process_environment("orca"),
                timeout=float(input_data.timeout_seconds),
            )
            duration_ms = round((time.time() - start_time) * 1000, 1)
            out_text = stdout_bytes.decode("utf-8", errors="replace").strip()
            return EngineOutput(
                stdout_content=out_text,
                exit_code=return_code,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.ORCA.value
            )
        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.ORCA.value,
                error=f"Orca error: {repr(e)}"
            )

    async def execute_workspace_agent(self, mission: WorkspaceAgentMission) -> WorkspaceAgentResult:
        """Autonomous Agent CLI mission executed via Orca runtime."""
        start_time = time.time()
        if not self.is_available():
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.ORCA.value,
                seat_role=mission.seat_role,
                error=f"Orca CLI binary not found at '{self.binary_path}'"
            )

        leaf_name = mission.module_name.split("/")[-1]
        src_rel = mission.target_source_rel_path or f"src/{mission.module_name}.py"
        test_rel = mission.target_test_rel_path or f"tests/test_{leaf_name}.py"
        src_file = os.path.join(mission.workspace_path, src_rel)
        test_file = os.path.join(mission.workspace_path, test_rel)
        test_cmd = mission.test_runner_command or f"python -m unittest tests/test_{leaf_name}.py"

        has_files = os.path.exists(src_file) and os.path.exists(test_file)
        test_passed = False
        test_log = ""
        if os.path.exists(test_file):
            try:
                test_env = os.environ.copy()
                test_env["PYTHONPATH"] = mission.workspace_path
                from app.sandbox import run_workspace_command
                tp = await run_blocking_operation(run_workspace_command,
                    split_test_command(test_cmd),
                    mission.workspace_path,
                    env=test_env,
                    timeout=30
                )
                test_passed = (tp.returncode == 0)
                test_log = tp.stdout + "\n" + tp.stderr
            except Exception as ex:
                test_log = str(ex)

        duration_ms = round((time.time() - start_time) * 1000, 1)
        return WorkspaceAgentResult(
            success=bool(has_files and test_passed),
            task_id=mission.task_id,
            workspace_path=mission.workspace_path,
            engine_used=EngineKind.ORCA.value,
            seat_role=mission.seat_role,
            source_file=src_file if os.path.exists(src_file) else "",
            test_file=test_file if os.path.exists(test_file) else "",
            test_passed=test_passed,
            test_output=test_log,
            duration_ms=duration_ms
        )
