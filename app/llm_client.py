import os
import json
import httpx
from typing import Optional, Dict, Any, List

OMNIROUTE_URL = os.getenv("OMNIROUTE_URL", "http://127.0.0.1:20128/v1")
OMNIROUTE_API_KEY = os.getenv("OMNIROUTE_API_KEY", "local")

# Tiered model routing via OmniRoute:
# - 'reasoning': Strong reasoning model for PRD, Architecture, WBS Planning & Security/Quality Review
# - 'fast': High-speed coding/execution model for implementation & rapid iterations
REASONING_MODELS = [
    os.getenv("AISDO_REASONING_MODEL", "dva/claude-sonnet-4-6-thinking"),
    "dva/gpt-5-6-terra-xhigh",
    "dva/claude-sonnet-5-high",
    "auto/pro-reasoning",
    "auto/best-reasoning"
]
FAST_MODELS = [
    os.getenv("AISDO_FAST_MODEL", "dva/deepseek-v4-flash-high"),
    "dva/glm-5-3-flash-high",
    "dva/gpt-5-6-luna-high",
    "auto/best-coding-fast",
    "auto/best-fast"
]


class LLMClient:
    def __init__(self, base_url: str = OMNIROUTE_URL, api_key: str = OMNIROUTE_API_KEY):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        tier: str = "reasoning",
        temperature: float = 0.3,
        max_tokens: int = 3000,
        timeout: float = 45.0
    ) -> str:
        candidate_models = [model] if model else (REASONING_MODELS if tier == "reasoning" else FAST_MODELS)
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        async with httpx.AsyncClient(timeout=timeout) as client:
            for target_model in candidate_models:
                payload = {
                    "model": target_model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens
                }
                try:
                    resp = await client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
                    if resp.status_code == 200:
                        data = resp.json()
                        choices = data.get("choices", [])
                        if choices and len(choices) > 0:
                            content = choices[0].get("message", {}).get("content", "")
                            if content and content.strip():
                                return content.strip()
                    else:
                        print(f"[LLMClient] Model '{target_model}' returned {resp.status_code}: {resp.text[:160]}")
                except Exception as e:
                    print(f"[LLMClient] Model '{target_model}' call error: {repr(e)}")

        return ""


llm_client = LLMClient()
