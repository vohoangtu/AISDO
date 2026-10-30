import json
import os
import time
from typing import Dict, Any, Optional, List

from app.engines.base import BaseComputeEngine, EngineInput, EngineOutput, EngineKind, WorkspaceAgentMission, WorkspaceAgentResult
from app.engines.antigravity_engine import AntigravityEngine
from app.engines.openai_compat_engine import OpenAiCompatibleEngine
from app.engines.claude_code_engine import ClaudeCodeEngine
from app.engines.codex_engine import CodexEngine
from app.engines.orca_engine import OrcaEngine
from app.engines.mock_engine import MockComputeEngine

CONFIG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "engine_config.json")


class EngineRouter:
    """Engine Router referencing AgentPersona router.rs architecture.
    Manages Compute Engines, dynamic dispatch, settings persistence, and health testing.
    """

    def __init__(self, config_path: str = CONFIG_FILE):
        self.config_path = config_path
        self.engines: Dict[EngineKind, BaseComputeEngine] = {}
        self.config: Dict[str, Any] = self._load_default_config()

        self._load_config()
        self._init_engines()

    def _load_default_config(self) -> Dict[str, Any]:
        return {
            "active_engine": EngineKind.ANTIGRAVITY.value,
            "antigravity": {
                "binary_path": "",
                "model": "gemini-3.8-flash-high"
            },
            "openai_compat": {
                "base_url": os.getenv("OPENAI_BASE_URL") or os.getenv("OMNIROUTE_URL", "http://localhost:11434/v1"),
                "api_key": os.getenv("OPENAI_API_KEY", "ollama"),
                "model": os.getenv("OPENAI_MODEL", "qwen2.5-coder:latest")
            },
            "claude_code": {
                "binary_path": ""
            },
            "codex": {
                "binary_path": "",
                "model": "o3-mini"
            },
            "orca": {
                "binary_path": ""
            }
        }

    def _load_config(self):
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                    self.config.update(saved)
            except Exception as e:
                print(f"[EngineRouter] Warning loading config: {e}")

    def save_config(self, new_cfg: Optional[Dict[str, Any]] = None):
        if new_cfg:
            self.config.update(new_cfg)
        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
            self._init_engines()
        except Exception as e:
            print(f"[EngineRouter] Error saving config: {e}")

    def _init_engines(self):
        # 1. Antigravity Engine
        agy_cfg = self.config.get("antigravity", {})
        agy_bin = agy_cfg.get("binary_path") or None
        agy_model = agy_cfg.get("model") or None
        self.engines[EngineKind.ANTIGRAVITY] = AntigravityEngine(binary_path=agy_bin, default_model=agy_model)

        # 2. OpenAI-Compatible Engine
        oai_cfg = self.config.get("openai_compat", {})
        self.engines[EngineKind.OPENAI_COMPAT] = OpenAiCompatibleEngine(
            base_url=oai_cfg.get("base_url") or "http://localhost:11434/v1",
            api_key=oai_cfg.get("api_key") or "ollama",
            default_model=oai_cfg.get("model") or "qwen2.5-coder"
        )

        # 3. Claude Code CLI Engine
        claude_cfg = self.config.get("claude_code", {})
        self.engines[EngineKind.CLAUDE_CODE] = ClaudeCodeEngine(
            binary_path=claude_cfg.get("binary_path") or None
        )

        # 4. Codex CLI Engine
        codex_cfg = self.config.get("codex", {})
        self.engines[EngineKind.CODEX] = CodexEngine(
            binary_path=codex_cfg.get("binary_path") or None,
            default_model=codex_cfg.get("model") or "o3-mini"
        )

        # 5. Orca CLI Engine
        orca_cfg = self.config.get("orca", {})
        self.engines[EngineKind.ORCA] = OrcaEngine(
            binary_path=orca_cfg.get("binary_path") or None
        )

        # 6. Deterministic Mock Engine
        self.engines[EngineKind.MOCK] = MockComputeEngine()

        # Auto fallback: If selected engine is not available, try Antigravity, then OpenAI
        active_key = self.config.get("active_engine", EngineKind.ANTIGRAVITY.value)
        try:
            current_kind = EngineKind(active_key)
        except Exception:
            current_kind = EngineKind.ANTIGRAVITY

        if not self.engines.get(current_kind) or not self.engines[current_kind].is_available():
            if self.engines[EngineKind.ANTIGRAVITY].is_available():
                self.config["active_engine"] = EngineKind.ANTIGRAVITY.value
            elif self.engines[EngineKind.OPENAI_COMPAT].is_available():
                self.config["active_engine"] = EngineKind.OPENAI_COMPAT.value

    def get_status(self) -> Dict[str, Any]:
        result = {
            "active_engine": self.config.get("active_engine"),
            "engines": {}
        }
        for kind, engine in self.engines.items():
            result["engines"][kind.value] = {
                "available": engine.is_available(),
                "kind": kind.value
            }
        result["config"] = self.config
        return result

    async def dispatch_workspace_agent(
        self,
        mission: WorkspaceAgentMission,
        preferred: Optional[EngineKind] = None
    ) -> WorkspaceAgentResult:
        """Dispatches an autonomous coding & testing mission directly to the active Agent CLI."""
        force_mock = os.getenv("AISDO_FORCE_MOCK_AGENT") == "1"
        if force_mock and preferred is None:
            preferred = EngineKind.MOCK

        target_kind_val = preferred.value if preferred else self.config.get("active_engine")
        try:
            target_kind = EngineKind(target_kind_val)
        except Exception:
            target_kind = EngineKind.ANTIGRAVITY

        primary_engine = self.engines.get(target_kind)
        # Priority order for autonomous tool-using agent execution: Antigravity, Claude Code, Codex, Orca
        cli_priority = [EngineKind.ANTIGRAVITY, EngineKind.CLAUDE_CODE, EngineKind.CODEX, EngineKind.ORCA]
        allow_mock = (os.getenv("AISDO_ALLOW_MOCK_FALLBACK") == "1") or (os.getenv("AISDO_TEST_MODE") == "1") or force_mock
        if allow_mock:
            cli_priority.append(EngineKind.MOCK)

        candidate_kinds = []
        if primary_engine and primary_engine.is_available():
            candidate_kinds.append(target_kind)
        for k in cli_priority:
            if k not in candidate_kinds and self.engines.get(k) and self.engines[k].is_available():
                candidate_kinds.append(k)

        if not candidate_kinds:
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used="none",
                seat_role=mission.seat_role,
                error="No autonomous Agent CLI (agy, claude, codex, orca) is available on the system path."
            )

        last_result = None
        for cand_kind in candidate_kinds:
            eng = self.engines[cand_kind]
            try:
                res = await eng.execute_workspace_agent(mission)
                if res.success:
                    return res
                last_result = res
            except NotImplementedError:
                continue
            except Exception as e:
                last_result = WorkspaceAgentResult(
                    success=False,
                    task_id=mission.task_id,
                    workspace_path=mission.workspace_path,
                    engine_used=cand_kind.value,
                    seat_role=mission.seat_role,
                    error=f"Agent CLI '{cand_kind.value}' failed: {repr(e)}"
                )

        return last_result or WorkspaceAgentResult(
            success=False,
            task_id=mission.task_id,
            workspace_path=mission.workspace_path,
            engine_used="none",
            seat_role=mission.seat_role,
            error="All autonomous agent CLIs failed to complete workspace mission."
        )

    async def dispatch(
        self,
        input_data: EngineInput,
        preferred: Optional[EngineKind] = None
    ) -> EngineOutput:
        target_kind_val = preferred.value if preferred else self.config.get("active_engine")
        try:
            target_kind = EngineKind(target_kind_val)
        except Exception:
            target_kind = EngineKind.ANTIGRAVITY

        engine = self.engines.get(target_kind)
        if not engine or not engine.is_available():
            # Fallback to any available engine
            for k, eng in self.engines.items():
                if eng.is_available():
                    engine = eng
                    target_kind = k
                    break

        if not engine:
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=0,
                engine_used="none",
                error="No compute engine available"
            )

        output = await engine.execute(input_data)
        if output.error and output.exit_code != 0:
            # Try secondary engine if primary failed
            for alt_kind, alt_engine in self.engines.items():
                if alt_kind != target_kind and alt_engine.is_available():
                    alt_out = await alt_engine.execute(input_data)
                    if not alt_out.error and alt_out.stdout_content:
                        return alt_out

        return output

    async def test_connection(self, engine_kind_str: Optional[str] = None) -> Dict[str, Any]:
        """Runs a live test prompt to verify connection."""
        start = time.time()
        kind = None
        if engine_kind_str:
            try:
                kind = EngineKind(engine_kind_str)
            except Exception:
                kind = None

        test_input = EngineInput(
            prompt_or_command="Xin chào, bạn là AI Engine nào? Trả lời ngắn gọn 1 câu.",
            system_context="Bạn là một AI Compute Engine chuyên nghiệp.",
            timeout_seconds=25
        )
        output = await self.dispatch(test_input, preferred=kind)
        duration_ms = round((time.time() - start) * 1000, 1)

        success = bool(output.stdout_content and not output.error)
        return {
            "success": success,
            "engine_used": output.engine_used,
            "model_used": output.model_used,
            "response": output.stdout_content,
            "error": output.error,
            "latency_ms": duration_ms
        }


engine_router = EngineRouter()
