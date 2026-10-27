import httpx
import time
from typing import Optional

from app.engines.base import BaseComputeEngine, EngineInput, EngineOutput, EngineKind


class OpenAiCompatibleEngine(BaseComputeEngine):
    """OpenAI-Compatible Engine (referencing AgentPersona OpenAiCompatibleEngine).
    Supports OpenAI, Ollama (local offline), DeepSeek, vLLM, LM Studio, and OmniRoute.
    """

    def __init__(self, base_url: str = "http://localhost:11434/v1", api_key: str = "ollama", default_model: str = "qwen2.5-coder"):
        self.base_url = (base_url or "http://localhost:11434/v1").rstrip("/")
        self.api_key = api_key or "local"
        self.default_model = default_model or "default"

    def engine_kind(self) -> EngineKind:
        return EngineKind.OPENAI_COMPAT

    def is_available(self) -> bool:
        return bool(self.base_url)

    async def execute(self, input_data: EngineInput) -> EngineOutput:
        start_time = time.time()
        url = f"{self.base_url}/chat/completions"

        messages = []
        if input_data.system_context.strip():
            messages.append({"role": "system", "content": input_data.system_context.strip()})
        messages.append({"role": "user", "content": input_data.prompt_or_command.strip()})

        target_model = input_data.model or self.default_model

        headers = {
            "Content-Type": "application/json"
        }
        if self.api_key and self.api_key.strip():
            headers["Authorization"] = f"Bearer {self.api_key.strip()}"

        payload = {
            "model": target_model,
            "messages": messages,
            "temperature": input_data.temperature,
            "max_tokens": input_data.max_tokens
        }

        try:
            async with httpx.AsyncClient(timeout=float(input_data.timeout_seconds)) as client:
                resp = await client.post(url, headers=headers, json=payload)
                duration_ms = round((time.time() - start_time) * 1000, 1)

                if resp.status_code == 200:
                    data = resp.json()
                    choices = data.get("choices", [])
                    content = ""
                    if choices and len(choices) > 0:
                        content = choices[0].get("message", {}).get("content", "")

                    return EngineOutput(
                        stdout_content=(content or "").strip(),
                        exit_code=0,
                        execution_duration_ms=duration_ms,
                        engine_used=EngineKind.OPENAI_COMPAT.value,
                        model_used=target_model
                    )
                else:
                    err_msg = f"HTTP {resp.status_code}: {resp.text[:200]}"
                    return EngineOutput(
                        stdout_content="",
                        exit_code=resp.status_code,
                        execution_duration_ms=duration_ms,
                        engine_used=EngineKind.OPENAI_COMPAT.value,
                        model_used=target_model,
                        error=err_msg
                    )

        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.OPENAI_COMPAT.value,
                model_used=target_model,
                error=f"OpenAI-Compatible API call failed: {repr(e)}"
            )
