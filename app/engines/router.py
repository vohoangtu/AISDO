import json
import os
import tempfile
import time
import stat
import errno
from typing import Dict, Any, Optional, List

from app.engines.base import BaseComputeEngine, EngineInput, EngineOutput, EngineKind, WorkspaceAgentMission, WorkspaceAgentResult
from app.engines.antigravity_engine import AntigravityEngine
from app.engines.openai_compat_engine import OpenAiCompatibleEngine
from app.engines.claude_code_engine import ClaudeCodeEngine
from app.engines.codex_engine import CodexEngine
from app.engines.orca_engine import OrcaEngine
from app.engines.mock_engine import MockComputeEngine
from app.engines.fake_engine import FakeEngine
from app.privacy import project_privacy_mode_enabled
from app.generation_errors import engine_failure

CONFIG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "engine_config.json")
MAX_CONFIG_BYTES = 1_000_000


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
                "model": ""
            },
            "orca": {
                "binary_path": ""
            }
        }

    def _load_config(self):
        if os.path.exists(self.config_path):
            try:
                if os.path.islink(self.config_path):
                    raise ValueError("Engine config must not be a symlink")
                flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
                try:
                    fd = os.open(self.config_path, flags)
                except OSError as exc:
                    if exc.errno == errno.ELOOP:
                        raise ValueError("Engine config must not be a symlink") from exc
                    raise
                with os.fdopen(fd, "rb") as f:
                    file_stat = os.fstat(f.fileno())
                    if not stat.S_ISREG(file_stat.st_mode) or file_stat.st_size > MAX_CONFIG_BYTES:
                        raise ValueError("Engine config must be a bounded regular file")
                    if os.name == "posix" and (
                        file_stat.st_uid != os.geteuid() or file_stat.st_nlink != 1
                    ):
                        raise ValueError("Engine config must be owned by the service user and have one link")
                    raw = f.read(MAX_CONFIG_BYTES + 1)
                    if os.name == "posix":
                        # Restrict permissions on the opened inode without following a path symlink.
                        os.fchmod(f.fileno(), 0o600)
                if len(raw) > MAX_CONFIG_BYTES:
                    raise ValueError("Engine config exceeds the size limit")
                saved = json.loads(raw.decode("utf-8"))
                if not isinstance(saved, dict):
                    raise ValueError("Engine config must contain a JSON object")
                self.config.update(saved)
            except Exception as e:
                print(f"[EngineRouter] Warning loading config ({type(e).__name__})")

    def save_config(self, new_cfg: Optional[Dict[str, Any]] = None):
        if new_cfg:
            self.config.update(new_cfg)
        config_dir = os.path.dirname(self.config_path)
        os.makedirs(config_dir, exist_ok=True)
        temp_path = None
        try:
            fd, temp_path = tempfile.mkstemp(prefix=".engine_config.", dir=config_dir, text=True)
            if os.name == "posix":
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
            os.replace(temp_path, self.config_path)
            temp_path = None
            self._init_engines()
        except Exception as e:
            print(f"[EngineRouter] Error saving config ({type(e).__name__})")
        finally:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass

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
            default_model=codex_cfg.get("model") or None
        )

        # 5. Orca CLI Engine
        orca_cfg = self.config.get("orca", {})
        self.engines[EngineKind.ORCA] = OrcaEngine(
            binary_path=orca_cfg.get("binary_path") or None
        )

        # 6. Deterministic Mock Engine
        self.engines[EngineKind.MOCK] = MockComputeEngine()

        # 7. Offline fake engine. It answers document and review prompts without a network.
        self.engines[EngineKind.FAKE] = FakeEngine()

        # Keep the configured provider selected even when it is unavailable. Silent
        # provider changes can send project prompts/source to a different service.

    def selected_kind(self, preferred: Optional[EngineKind] = None) -> EngineKind:
        if preferred is not None:
            return preferred
        raw = os.getenv("AISDO_AI_ENGINE", "").strip().lower().replace("-", "_")
        aliases = {"openai": EngineKind.OPENAI_COMPAT.value, "openai_compatible": EngineKind.OPENAI_COMPAT.value}
        raw = aliases.get(raw, raw)
        if raw:
            try:
                return EngineKind(raw)
            except ValueError:
                return EngineKind.ANTIGRAVITY
        try:
            return EngineKind(self.config.get("active_engine"))
        except ValueError:
            return EngineKind.ANTIGRAVITY

    def _apply_runtime_overrides(self) -> None:
        """Env selects the live provider. Secrets stay in the process, not in saved config."""
        engine = self.engines.get(EngineKind.OPENAI_COMPAT)
        if isinstance(engine, OpenAiCompatibleEngine):
            base = os.getenv("AISDO_OPENAI_BASE_URL") or os.getenv("OPENAI_BASE_URL")
            model = os.getenv("AISDO_OPENAI_MODEL") or os.getenv("OPENAI_MODEL")
            key = os.getenv("AISDO_OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY")
            if base:
                engine.base_url = base.rstrip("/")
            if model:
                engine.default_model = model
            if key:
                engine.api_key = key
            engine.configuration_error = OpenAiCompatibleEngine._validate_endpoint(engine.base_url)
        binary = os.getenv("AISDO_ANTIGRAVITY_BIN", "").strip()
        antigravity = self.engines.get(EngineKind.ANTIGRAVITY)
        if binary and antigravity is not None and hasattr(antigravity, "binary_path"):
            antigravity.binary_path = binary

    def describe(self) -> Dict[str, Any]:
        self._apply_runtime_overrides()
        kind = self.selected_kind()
        engine = self.engines.get(kind)
        missing = []
        if kind == EngineKind.ANTIGRAVITY and (engine is None or not engine.is_available()):
            missing.append("Chưa thấy binary Antigravity. Cài CLI hoặc đặt AISDO_ANTIGRAVITY_BIN.")
        if kind == EngineKind.OPENAI_COMPAT and isinstance(engine, OpenAiCompatibleEngine):
            if engine.configuration_error:
                missing.append("Base URL chưa hợp lệ. Đặt AISDO_OPENAI_BASE_URL (HTTPS nếu không phải máy cục bộ).")
            if not str(engine.default_model or "").strip():
                missing.append("Chưa có model. Đặt AISDO_OPENAI_MODEL.")
            if not str(engine.api_key or "").strip() and not engine.is_local_endpoint():
                missing.append("Chưa có API key. Đặt AISDO_OPENAI_API_KEY.")
        if kind == EngineKind.FAKE:
            missing = []
        ready = bool(engine and engine.is_available() and not missing)
        if kind == EngineKind.FAKE:
            message = "Đang dùng engine giả, không gọi mạng. Chỉ dùng cho test và diễn tập."
        elif ready and kind == EngineKind.OPENAI_COMPAT:
            message = f"Đang dùng OpenAI-compatible, model {engine.default_model}, base URL đã cấu hình."
        elif ready:
            message = f"Đang dùng engine {kind.value}."
        else:
            message = f"Engine {kind.value} chưa sẵn sàng. " + " ".join(missing)
        return {"kind": kind, "ready": ready, "missing": missing, "message": message}

    def get_status(self) -> Dict[str, Any]:
        described = self.describe()
        result = {
            "active_engine": described["kind"].value,
            "ready": described["ready"],
            "missing": described["missing"],
            "message": described["message"],
            "engines": {}
        }
        for kind, engine in self.engines.items():
            result["engines"][kind.value] = {
                "available": engine.is_available(),
                "kind": kind.value
            }
        safe_config = {key: value.copy() if isinstance(value, dict) else value for key, value in self.config.items()}
        openai_config = safe_config.get("openai_compat", {})
        live = self.engines.get(EngineKind.OPENAI_COMPAT)
        if isinstance(openai_config, dict):
            openai_config["base_url"] = getattr(live, "base_url", openai_config.get("base_url", ""))
            openai_config["model"] = getattr(live, "default_model", openai_config.get("model", ""))
            openai_config["api_key_configured"] = bool(getattr(live, "api_key", ""))
            openai_config["api_key"] = ""
        result["config"] = safe_config
        return result

    async def dispatch_workspace_agent(
        self,
        mission: WorkspaceAgentMission,
        preferred: Optional[EngineKind] = None
    ) -> WorkspaceAgentResult:
        """Dispatches an autonomous coding & testing mission directly to the active Agent CLI."""
        if project_privacy_mode_enabled():
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used="privacy-policy",
                seat_role=mission.seat_role,
                error="Project privacy mode blocks external autonomous agent CLIs."
            )
        force_mock = os.getenv("AISDO_FORCE_MOCK_AGENT") == "1"
        if force_mock and preferred is None:
            preferred = EngineKind.MOCK
        self._apply_runtime_overrides()
        if preferred is None and self.selected_kind() == EngineKind.FAKE:
            preferred = EngineKind.FAKE

        target_kind = preferred or self.selected_kind()

        allow_mock = (os.getenv("AISDO_ALLOW_MOCK_FALLBACK") == "1") or (os.getenv("AISDO_TEST_MODE") == "1") or force_mock
        if target_kind == EngineKind.MOCK and not allow_mock:
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=target_kind.value,
                seat_role=mission.seat_role,
                error="Mock agent execution is disabled outside explicit test/mock mode."
            )

        engine = self.engines.get(target_kind)
        if not engine or not engine.is_available():
            engine = None
        if engine is None and allow_mock:
            engine = self.engines.get(EngineKind.MOCK)
            target_kind = EngineKind.MOCK
        if not engine or not engine.is_available():
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=target_kind.value,
                seat_role=mission.seat_role,
                error=f"Configured agent engine '{target_kind.value}' is unavailable; no alternate provider was selected."
            )

        try:
            return await engine.execute_workspace_agent(mission)
        except NotImplementedError:
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=target_kind.value,
                seat_role=mission.seat_role,
                error=f"Configured engine '{target_kind.value}' does not support workspace-agent missions."
            )
        except Exception as e:
            if allow_mock and target_kind != EngineKind.MOCK:
                mock_engine = self.engines.get(EngineKind.MOCK)
                if mock_engine and mock_engine.is_available():
                    return await mock_engine.execute_workspace_agent(mission)
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=target_kind.value,
                seat_role=mission.seat_role,
                error=f"Agent CLI '{target_kind.value}' failed: {type(e).__name__}"
            )

    async def dispatch(
        self,
        input_data: EngineInput,
        preferred: Optional[EngineKind] = None
    ) -> EngineOutput:
        if project_privacy_mode_enabled():
            self._apply_runtime_overrides()
            if self.selected_kind(preferred) == EngineKind.FAKE:
                return await self.engines[EngineKind.FAKE].execute(input_data)
            local_engine = self.engines.get(EngineKind.OPENAI_COMPAT)
            if (not isinstance(local_engine, OpenAiCompatibleEngine)
                    or not local_engine.is_available()
                    or not local_engine.is_local_endpoint()):
                return EngineOutput(
                    stdout_content="",
                    exit_code=-1,
                    execution_duration_ms=0,
                    engine_used=EngineKind.OPENAI_COMPAT.value,
                    error=("Project privacy mode requires an available loopback OpenAI-compatible endpoint; "
                           "no remote provider was contacted."),
                )
            return await local_engine.execute(input_data)

        self._apply_runtime_overrides()
        target_kind = self.selected_kind(preferred)

        engine = self.engines.get(target_kind)
        if not engine or not engine.is_available():
            engine = None

        if engine is None:
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=0,
                engine_used=target_kind.value,
                error=f"Configured compute engine '{target_kind.value}' is unavailable; no alternate provider was selected."
            )

        return await engine.execute(input_data)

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

        success = bool(output.stdout_content.strip() and output.exit_code == 0 and not output.error)
        failure = None if success else engine_failure(output)
        return {
            "success": success,
            "engine_used": output.engine_used,
            "model_used": output.model_used,
            "response": output.stdout_content if success else "",
            "error": None if success else failure.message,
            "error_code": None if success else failure.code,
            "action": None if success else failure.action,
            "latency_ms": duration_ms
        }


engine_router = EngineRouter()
