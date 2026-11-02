import ipaddress
import json
import httpx
import time
from typing import Optional
from urllib.parse import urlsplit

from app.engines.base import BaseComputeEngine, EngineInput, EngineOutput, EngineKind

MAX_UPSTREAM_RESPONSE_BYTES = 8_000_000


class OpenAiCompatibleEngine(BaseComputeEngine):
    """OpenAI-Compatible Engine (referencing AgentPersona OpenAiCompatibleEngine).
    Supports OpenAI, Ollama (local offline), DeepSeek, vLLM, LM Studio, and OmniRoute.
    """

    def __init__(self, base_url: str = "http://localhost:11434/v1", api_key: str = "ollama", default_model: str = "qwen2.5-coder"):
        self.base_url = (base_url or "http://localhost:11434/v1").rstrip("/")
        self.api_key = api_key or "local"
        self.default_model = default_model or "default"
        self.configuration_error = self._validate_endpoint(self.base_url)

    @staticmethod
    def _validate_endpoint(base_url: str) -> Optional[str]:
        if not isinstance(base_url, str) or not base_url or len(base_url) > 2048:
            return "OpenAI-compatible endpoint URL is invalid"
        try:
            endpoint = urlsplit(base_url)
            port = endpoint.port
        except ValueError:
            return "OpenAI-compatible endpoint URL is invalid"
        if (
            endpoint.scheme not in {"http", "https"}
            or not endpoint.hostname
            or endpoint.username is not None
            or endpoint.password is not None
            or endpoint.query
            or endpoint.fragment
        ):
            return "Endpoint must be an HTTP(S) URL without embedded credentials, query, or fragment"
        if port is not None and not 1 <= port <= 65535:
            return "OpenAI-compatible endpoint port is invalid"
        if endpoint.scheme == "http":
            host = endpoint.hostname.rstrip(".").lower()
            try:
                loopback = ipaddress.ip_address(host).is_loopback
            except ValueError:
                loopback = host == "localhost"
            if not loopback:
                return "Non-loopback OpenAI-compatible endpoints must use HTTPS"
        return None

    def engine_kind(self) -> EngineKind:
        return EngineKind.OPENAI_COMPAT

    def is_available(self) -> bool:
        return self.configuration_error is None

    def is_local_endpoint(self) -> bool:
        """Whether requests are restricted to an IP loopback/local host."""
        if self.configuration_error:
            return False
        endpoint = urlsplit(self.base_url)
        host = (endpoint.hostname or "").rstrip(".").lower()
        try:
            return ipaddress.ip_address(host).is_loopback
        except ValueError:
            return host == "localhost"

    async def execute(self, input_data: EngineInput) -> EngineOutput:
        start_time = time.time()
        if self.configuration_error:
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=round((time.time() - start_time) * 1000, 1),
                engine_used=EngineKind.OPENAI_COMPAT.value,
                model_used=self.default_model,
                error=f"OpenAI-compatible engine configuration error: {self.configuration_error}",
            )
        url = f"{self.base_url}/chat/completions"

        messages = []
        if input_data.system_context.strip():
            messages.append({"role": "system", "content": input_data.system_context.strip()})
        messages.append({"role": "user", "content": input_data.prompt_or_command.strip()})

        target_model = input_data.model or self.default_model

        headers = {
            "Content-Type": "application/json",
            # Parse a bounded representation without allowing a compressed
            # response to expand beyond the byte limit in server memory.
            "Accept-Encoding": "identity",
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
            async with httpx.AsyncClient(
                timeout=float(input_data.timeout_seconds),
                trust_env=False,
                follow_redirects=False,
            ) as client:
                async with client.stream("POST", url, headers=headers, json=payload) as resp:
                    duration_ms = round((time.time() - start_time) * 1000, 1)
                    if resp.status_code != 200:
                        # Upstream error bodies may echo prompts or credentials;
                        # keep them out of logs and API error messages.
                        return EngineOutput(
                            stdout_content="",
                            exit_code=resp.status_code,
                            execution_duration_ms=duration_ms,
                            engine_used=EngineKind.OPENAI_COMPAT.value,
                            model_used=target_model,
                            error=f"HTTP {resp.status_code}: upstream request failed",
                        )

                    content_length = resp.headers.get("Content-Length")
                    if content_length is not None:
                        try:
                            declared_size = int(content_length)
                        except ValueError:
                            declared_size = MAX_UPSTREAM_RESPONSE_BYTES + 1
                        if declared_size < 0 or declared_size > MAX_UPSTREAM_RESPONSE_BYTES:
                            return EngineOutput(
                                stdout_content="",
                                exit_code=-1,
                                execution_duration_ms=duration_ms,
                                engine_used=EngineKind.OPENAI_COMPAT.value,
                                model_used=target_model,
                                error="OpenAI-compatible response exceeded the 8 MB limit",
                            )

                    response_body = bytearray()
                    async for chunk in resp.aiter_raw():
                        if len(response_body) + len(chunk) > MAX_UPSTREAM_RESPONSE_BYTES:
                            return EngineOutput(
                                stdout_content="",
                                exit_code=-1,
                                execution_duration_ms=round((time.time() - start_time) * 1000, 1),
                                engine_used=EngineKind.OPENAI_COMPAT.value,
                                model_used=target_model,
                                error="OpenAI-compatible response exceeded the 8 MB limit",
                            )
                        response_body.extend(chunk)
                    data = json.loads(response_body)
                    choices = data.get("choices", []) if isinstance(data, dict) else []
                    content = ""
                    if choices and isinstance(choices[0], dict):
                        message = choices[0].get("message", {})
                        if isinstance(message, dict):
                            content = message.get("content", "")

                    return EngineOutput(
                        stdout_content=content.strip() if isinstance(content, str) else "",
                        exit_code=0,
                        execution_duration_ms=round((time.time() - start_time) * 1000, 1),
                        engine_used=EngineKind.OPENAI_COMPAT.value,
                        model_used=target_model
                    )

        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.OPENAI_COMPAT.value,
                model_used=target_model,
                error=f"OpenAI-Compatible API call failed ({type(e).__name__})"
            )
