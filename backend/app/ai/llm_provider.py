import json
import logging
import time
from typing import Any, Optional

import httpx
from openai import OpenAI

from app.config.settings import get_settings

logger = logging.getLogger("diffsentry.llm")

# Approximate USD per 1M tokens for observability cost estimation
MODEL_PRICING_PER_1M = {
    "llama-3.3-70b-versatile": (0.59, 0.79),
    "llama-3.1-8b-instant": (0.05, 0.08),
    "mixtral-8x7b-32768": (0.24, 0.24),
    "gpt-4o-mini": (0.15, 0.60),
}


class LLMClient:
    def __init__(self, provider: Optional[str] = None, model: Optional[str] = None):
        settings = get_settings()
        self.provider = provider or settings.LLM_PROVIDER
        if self.provider == "openai_compatible" and settings.OPENAI_COMPATIBLE_API_KEY:
            self.api_key = settings.OPENAI_COMPATIBLE_API_KEY
            self.base_url = settings.OPENAI_COMPATIBLE_BASE_URL or "https://api.openai.com/v1"
        else:
            self.provider = "groq"
            self.api_key = settings.GROQ_API_KEY
            self.base_url = settings.GROQ_BASE_URL

        self.default_model = model or settings.GROQ_DEFAULT_MODEL
        self.fallback_model = settings.GROQ_FALLBACK_MODEL

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and not self.api_key.startswith("your-"))

    def list_supported_models(self) -> list[str]:
        if not self.is_configured:
            return []
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(
                    f"{self.base_url.rstrip('/')}/models",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                if resp.status_code == 200:
                    return [m["id"] for m in resp.json().get("data", []) if m.get("id")]
        except Exception as exc:
            logger.warning("Could not list provider models: %s", exc)
        return []

    def estimate_cost(self, model_name: str, input_tokens: int, output_tokens: int) -> float:
        in_rate, out_rate = MODEL_PRICING_PER_1M.get(model_name, (0.30, 0.50))
        return round((input_tokens / 1_000_000) * in_rate + (output_tokens / 1_000_000) * out_rate, 6)

    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        if not self.is_configured:
            return {
                "ok": False,
                "error": "LLM API key is not configured.",
                "model_used": model or self.default_model,
                "input_tokens": 0,
                "output_tokens": 0,
                "latency_ms": 0,
                "retry_count": 0,
                "estimated_cost_usd": 0.0,
                "data": None,
            }

        client = OpenAI(api_key=self.api_key, base_url=self.base_url, timeout=35.0)
        candidates = [model or self.default_model]
        if self.fallback_model and self.fallback_model not in candidates:
            candidates.append(self.fallback_model)

        supported = self.list_supported_models()
        if supported:
            filtered = [m for m in candidates if m in supported]
            if not filtered:
                filtered = [supported[0]]
            candidates = filtered

        retries = 0
        last_error = ""
        for candidate_model in candidates:
            for attempt in range(2):
                started = time.perf_counter()
                try:
                    resp = client.chat.completions.create(
                        model=candidate_model,
                        temperature=temperature,
                        response_format={"type": "json_object"},
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    )
                    latency_ms = int((time.perf_counter() - started) * 1000)
                    raw = resp.choices[0].message.content or "{}"
                    parsed = json.loads(raw)
                    usage = resp.usage
                    in_tok = int(getattr(usage, "prompt_tokens", 0) or 0)
                    out_tok = int(getattr(usage, "completion_tokens", 0) or 0)
                    return {
                        "ok": True,
                        "error": None,
                        "model_used": candidate_model,
                        "input_tokens": in_tok,
                        "output_tokens": out_tok,
                        "latency_ms": latency_ms,
                        "retry_count": retries,
                        "estimated_cost_usd": self.estimate_cost(candidate_model, in_tok, out_tok),
                        "data": parsed,
                    }
                except Exception as exc:
                    retries += 1
                    last_error = str(exc)
                    logger.warning("LLM call failed on %s (attempt %d): %s", candidate_model, attempt + 1, exc)
                    time.sleep(0.5 * (attempt + 1))

        return {
            "ok": False,
            "error": last_error or "LLM request failed across all fallback models.",
            "model_used": candidates[0],
            "input_tokens": 0,
            "output_tokens": 0,
            "latency_ms": 0,
            "retry_count": retries,
            "estimated_cost_usd": 0.0,
            "data": None,
        }
