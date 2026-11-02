import os
from typing import Optional, Dict, Any, List

from app.engines.router import engine_router
from app.engines.base import EngineInput, EngineKind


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

        output = await self.router.dispatch(input_data)

        if output.stdout_content and output.exit_code == 0:
            return output.stdout_content.strip()

        if output.error:
            print(
                f"[LLMClient] Engine '{output.engine_used}' returned an error "
                f"(exit code {output.exit_code}); details are omitted to protect prompt and credential data."
            )

        return ""


llm_client = LLMClient()
