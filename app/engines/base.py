from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
import os
import shlex
from typing import Optional, Dict, Any, List


def split_test_command(command: str) -> List[str]:
    """Parse a configured test command without invoking a shell interpreter."""
    if not isinstance(command, str) or not command.strip():
        raise ValueError("Test command is empty")
    argv = shlex.split(command, posix=os.name != "nt")
    if not argv:
        raise ValueError("Test command is empty")
    return argv


class EngineKind(str, Enum):
    ANTIGRAVITY = "antigravity"
    OPENAI_COMPAT = "openai_compat"
    CLAUDE_CODE = "claude_code"
    CODEX = "codex"
    ORCA = "orca"
    MOCK = "mock"
    FAKE = "fake"


@dataclass
class EngineInput:
    prompt_or_command: str
    system_context: str = ""
    working_dir: str = ""
    model: Optional[str] = None
    temperature: float = 0.3
    max_tokens: int = 3000
    timeout_seconds: int = 60


@dataclass
class EngineOutput:
    stdout_content: str
    exit_code: int = 0
    execution_duration_ms: float = 0.0
    engine_used: str = ""
    model_used: str = ""
    error: Optional[str] = None
    files_modified: List[str] = field(default_factory=list)


@dataclass
class WorkspaceAgentMission:
    """Specification for an autonomous agent CLI mission executed directly in a workspace/worktree."""
    workspace_path: str
    task_id: str
    task_title: str
    module_name: str
    tech_stack: str = "python"
    action_type: str = "CREATE"
    description: str = ""
    acceptance_criteria: str = ""
    bounded_context: str = "core"
    depends_on: str = ""
    symbols_required: List[str] = field(default_factory=list)
    existing_source_file: Optional[str] = None
    existing_test_file: Optional[str] = None
    target_source_rel_path: str = ""
    target_test_rel_path: str = ""
    test_runner_command: Optional[str] = None
    seat_role: str = "alex_dev"  # "alex_dev" (Alex Senior Dev) or "charlie_qa" (Charlie QA Lead)
    timeout_seconds: int = 180
    model: Optional[str] = None
    extra_context: str = ""


@dataclass
class WorkspaceAgentResult:
    """Outcome of an autonomous Agent CLI execution inside the workspace."""
    success: bool
    task_id: str
    workspace_path: str
    engine_used: str
    seat_role: str
    source_file: str = ""
    test_file: str = ""
    test_passed: bool = False
    test_output: str = ""
    exit_code: int = 0
    duration_ms: float = 0.0
    stdout_content: str = ""
    self_healed: bool = False
    iterations_run: int = 1
    error: Optional[str] = None


class BaseComputeEngine(ABC):
    """Abstract Compute Engine referencing AgentPersona traits architecture."""

    @abstractmethod
    async def execute(self, input_data: EngineInput) -> EngineOutput:
        pass

    @abstractmethod
    def engine_kind(self) -> EngineKind:
        pass

    @abstractmethod
    def is_available(self) -> bool:
        pass

    async def execute_workspace_agent(self, mission: WorkspaceAgentMission) -> WorkspaceAgentResult:
        """Autonomous tool-using Agent CLI execution directly inside target workspace/worktree.
        Subclasses implement tool-calling workflows via CLI binaries.
        """
        raise NotImplementedError("This engine does not implement execute_workspace_agent")

