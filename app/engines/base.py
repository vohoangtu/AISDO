from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Dict, Any, List


class EngineKind(str, Enum):
    ANTIGRAVITY = "antigravity"
    OPENAI_COMPAT = "openai_compat"
    CLAUDE_CODE = "claude_code"
    MOCK = "mock"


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
