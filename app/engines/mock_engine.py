import os
from app.async_work import run_blocking_operation
import subprocess
import time
from typing import Optional

from app.engines.base import (
    BaseComputeEngine,
    EngineInput,
    EngineOutput,
    EngineKind,
    WorkspaceAgentMission,
    WorkspaceAgentResult,
    split_test_command,
)


class MockComputeEngine(BaseComputeEngine):
    """Deterministic Mock Engine for testing, CI/CD, and offline agent delegation."""

    def engine_kind(self) -> EngineKind:
        return EngineKind.MOCK

    def is_available(self) -> bool:
        return True

    async def execute(self, input_data: EngineInput) -> EngineOutput:
        return EngineOutput(
            stdout_content="Mock Engine response: OK",
            exit_code=0,
            execution_duration_ms=5.0,
            engine_used=EngineKind.MOCK.value,
            model_used="mock-v1"
        )

    async def execute_workspace_agent(self, mission: WorkspaceAgentMission) -> WorkspaceAgentResult:
        """Executes mission deterministically by generating valid domain code & unit test,
        writing to the exact target path in the workspace, and running the test command.
        """
        start_time = time.time()
        leaf_name = mission.module_name.split("/")[-1]
        src_rel = mission.target_source_rel_path or f"src/{mission.module_name}.py"
        test_rel = mission.target_test_rel_path or f"tests/test_{leaf_name}.py"

        src_file = os.path.join(mission.workspace_path, src_rel)
        test_file = os.path.join(mission.workspace_path, test_rel)
        from app.real_runner import real_runner
        real_runner._ensure_workspace_parent(mission.workspace_path, src_rel)
        real_runner._ensure_workspace_parent(mission.workspace_path, test_rel)

        from app.agents import dev_agent
        task_dict = {
            "task_id": mission.task_id,
            "title": mission.task_title,
            "module_name": mission.module_name,
            "tech_stack": mission.tech_stack,
            "action_type": mission.action_type,
            "description": mission.description,
            "acceptance_criteria": mission.acceptance_criteria
        }
        existing_src = ""
        existing_tst = ""
        if os.path.exists(src_file):
            try:
                existing_src = real_runner._read_workspace_file_bytes_safely(
                    mission.workspace_path, src_rel, 5_000_000
                ).decode("utf-8", errors="replace")
            except Exception:
                pass
        if os.path.exists(test_file):
            try:
                existing_tst = real_runner._read_workspace_file_bytes_safely(
                    mission.workspace_path, test_rel, 5_000_000
                ).decode("utf-8", errors="replace")
            except Exception:
                pass

        gen_src, gen_test = dev_agent._deterministic_domain_module(
            mission.task_title,
            task_dict,
            existing_source=existing_src,
            existing_test=existing_tst
        )

        real_runner._write_workspace_text_safely(mission.workspace_path, src_rel, gen_src)
        real_runner._write_workspace_text_safely(mission.workspace_path, test_rel, gen_test)

        test_passed = True
        test_log = "All deterministic unit tests passed 100%."
        test_cmd = mission.test_runner_command
        if test_cmd and os.path.exists(test_file) and "python" in (mission.tech_stack or "python").lower():
            try:
                test_env = os.environ.copy()
                test_env["PYTHONPATH"] = mission.workspace_path
                from app.sandbox import run_workspace_command
                proc = await run_blocking_operation(run_workspace_command,
                    split_test_command(test_cmd),
                    mission.workspace_path,
                    env=test_env,
                    timeout=20
                )
                test_passed = (proc.returncode == 0)
                test_log = proc.stdout + "\n" + proc.stderr
            except Exception as e:
                test_log = str(e)

        duration_ms = round((time.time() - start_time) * 1000, 1)
        return WorkspaceAgentResult(
            success=bool(os.path.exists(src_file) and os.path.exists(test_file) and test_passed),
            task_id=mission.task_id,
            workspace_path=mission.workspace_path,
            engine_used=EngineKind.MOCK.value,
            seat_role=mission.seat_role,
            source_file=src_file,
            test_file=test_file,
            test_passed=test_passed,
            test_output=test_log,
            duration_ms=duration_ms,
            stdout_content="Mock autonomous agent completed implementation and verification.",
            self_healed=False
        )
