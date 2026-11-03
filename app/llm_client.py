import os
import logging
from typing import Optional, Dict, Any, List

from app.generation_errors import GenerationError, engine_failure
from app.engines.router import engine_router
from app.engines.base import EngineInput, EngineKind

logger = logging.getLogger(__name__)


class LLMClient:
    """Unified Gateway referencing AgentPersona ComputeEngine architecture.
    Dispatches prompts dynamically to Antigravity CLI, OpenAI-compatible APIs (Ollama, DeepSeek, OpenAI),
    or Claude CLI based on user configuration.
    """

    def __init__(self):
        self.router = engine_router

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        tier: str = "reasoning",
        temperature: float = 0.3,
        max_tokens: int = 3000,
        timeout: float = 180.0
    ) -> str:
        system_parts = []
        user_parts = []
        for m in messages:
            role = m.get("role", "")
            content = m.get("content", "")
            if role == "system":
                system_parts.append(content)
            elif role == "user":
                user_parts.append(content)
            elif role == "assistant":
                user_parts.append(f"[Previous Context]\n{content}")

        system_context = "\n\n".join(system_parts).strip()
        user_prompt = "\n\n".join(user_parts).strip()

        # Optional global cap (seconds) so CI/tests never wait the full per-call timeout.
        cap = os.getenv("AISDO_LLM_TIMEOUT_CAP", "").strip()
        if cap:
            try:
                timeout = min(timeout, float(cap))
            except ValueError:
                pass

        input_data = EngineInput(
            prompt_or_command=user_prompt,
            system_context=system_context,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout_seconds=int(timeout)
        )

        try:
            output = await self.router.dispatch(input_data)
        except TimeoutError:
            raise GenerationError("AI_TIMEOUT", "AI không phản hồi trong thời gian cho phép.", "Kiểm tra kết nối và thử lại.") from None
        except Exception as exc:
            # Keep provider messages, prompts, and credentials out of both the
            # response and logs, but retain the exception class for diagnosis.
            exception_name = type(exc).__name__
            logger.error("AI engine dispatch raised %s", exception_name)
            if exception_name in {"ConnectError", "ConnectionError", "ConnectionRefusedError", "ConnectTimeout"}:
                raise GenerationError(
                    "AI_PROVIDER_UNREACHABLE",
                    "Không kết nối được tới engine AI đang cấu hình.",
                    "Kiểm tra trạng thái engine và Base URL trong Cấu hình AI, sau đó thử lại."
                ) from None
            raise GenerationError(
                "AI_DISPATCH_FAILED",
                f"Gateway không thể gọi engine AI ({exception_name}).",
                "Kiểm tra nhật ký máy chủ AISDO để xem chi tiết kỹ thuật, rồi kiểm tra cấu hình engine."
            ) from None

        if output.stdout_content and output.stdout_content.strip() and output.exit_code == 0 and not output.error:
            return output.stdout_content.strip()

        raise engine_failure(output)


llm_client = LLMClient()
