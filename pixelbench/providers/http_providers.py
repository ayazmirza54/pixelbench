"""HTTP adapters: OpenAI, OpenRouter, generic OpenAI-compatible (vLLM, LM Studio,
Ollama...) and Google Gemini. Token usage is taken from the provider response;
cost is computed from configured prices only (never guessed)."""

from __future__ import annotations

import base64
import time
from typing import Any

import httpx

from pixelbench.schemas import GenerationRequest, GenerationResponse

from .base import Provider, ProviderError, compute_cost


def _b64(img: bytes) -> str:
    return base64.b64encode(img).decode()


def _raise_for(resp: httpx.Response) -> None:
    if resp.status_code < 400:
        return
    body = resp.text[:400]
    retry = resp.status_code in (408, 409, 429) or resp.status_code >= 500
    raise ProviderError(f"HTTP {resp.status_code}: {body}", kind="infra", retryable=retry, status=resp.status_code)


async def _post(url: str, headers: dict, payload: dict, timeout: float) -> dict:
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=20)) as c:
            r = await c.post(url, headers=headers, json=payload)
    except (httpx.TimeoutException, httpx.NetworkError) as e:
        raise ProviderError(f"{type(e).__name__}: {e}", kind="infra", retryable=True) from e
    _raise_for(r)
    return r.json()


class OpenAIChatProvider(Provider):
    name = "openai"
    key_env = "OPENAI_API_KEY"
    default_base = "https://api.openai.com/v1"
    description = "OpenAI Chat Completions API."
    token_param = "max_completion_tokens"

    def base_url(self) -> str:
        return (self.cfg.base_url or self.default_base).rstrip("/")

    def headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
        k = self.api_key()
        if k:
            h["Authorization"] = f"Bearer {k}"
        return h

    def payload(self, req: GenerationRequest) -> dict[str, Any]:
        content: list[dict[str, Any]] = []
        for img, label in zip(req.images, req.image_labels or [""] * len(req.images)):
            if label:
                content.append({"type": "text", "text": label})
            content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{_b64(img)}", "detail": "high"}})
        content.append({"type": "text", "text": req.prompt})
        msgs = ([{"role": "system", "content": req.system}] if req.system else []) + [{"role": "user", "content": content}]
        p: dict[str, Any] = {"model": self.cfg.model, "messages": msgs, self.token_param: self.cfg.max_output_tokens}
        if self.cfg.reasoning and self.cfg.reasoning.get("effort"):
            p["reasoning_effort"] = self.cfg.reasoning["effort"]
        else:
            p["temperature"] = self.cfg.temperature
        return p

    async def generate(self, req: GenerationRequest, context: dict[str, Any] | None = None) -> GenerationResponse:
        if self.key_env and not self.api_key() and self.name != "openai-compatible":
            raise ProviderError(f"{self.key_env} is not set", kind="infra")
        t0 = time.perf_counter()
        data = await _post(f"{self.base_url()}/chat/completions", self.headers(), self.payload(req), self.cfg.timeout_s)
        lat = time.perf_counter() - t0
        try:
            choice = data["choices"][0]
            text = choice["message"].get("content") or ""
            if isinstance(text, list):
                text = "".join(p.get("text", "") for p in text)
        except (KeyError, IndexError) as e:
            raise ProviderError(f"unexpected response shape: {str(data)[:300]}", kind="infra") from e
        u = data.get("usage") or {}
        it, ot = u.get("prompt_tokens"), u.get("completion_tokens")
        cost = u.get("cost") if isinstance(u.get("cost"), (int, float)) else compute_cost(self.cfg, it, ot)
        return GenerationResponse(text=text, input_tokens=it, output_tokens=ot, cost_usd=cost, latency_s=lat,
                                  provider_model_id=data.get("model"), raw_finish_reason=choice.get("finish_reason"))


class OpenRouterProvider(OpenAIChatProvider):
    name = "openrouter"
    key_env = "OPENROUTER_API_KEY"
    default_base = "https://openrouter.ai/api/v1"
    description = "OpenRouter (OpenAI-compatible; reports per-request cost)."
    token_param = "max_tokens"

    def payload(self, req: GenerationRequest) -> dict[str, Any]:
        p = super().payload(req)
        p["usage"] = {"include": True}
        if self.cfg.reasoning:
            p.pop("reasoning_effort", None)
            p["reasoning"] = self.cfg.reasoning
        return p

    async def supports_vision(self) -> bool | None:
        try:
            async with httpx.AsyncClient(timeout=30) as c:
                r = await c.get(f"{self.base_url()}/models")
            for m in r.json().get("data", []):
                if m.get("id") == self.cfg.model:
                    return "image" in (m.get("architecture", {}).get("input_modalities") or [])
            return False
        except Exception:  # noqa: BLE001
            return None


class OpenAICompatibleProvider(OpenAIChatProvider):
    name = "openai-compatible"
    key_env = "OPENAI_COMPAT_API_KEY"  # optional for local servers
    default_base = "http://localhost:8000/v1"
    description = "Any OpenAI-compatible endpoint (vLLM, LM Studio, TGI...). Set base_url."
    token_param = "max_tokens"

    def configured(self) -> bool:
        return True


class OllamaProvider(OpenAICompatibleProvider):
    name = "ollama"
    key_env = None
    default_base = "http://localhost:11434/v1"
    description = "Local multimodal models served by Ollama (OpenAI-compatible API)."


class GeminiProvider(Provider):
    name = "gemini"
    key_env = "GEMINI_API_KEY"
    description = "Google Gemini (generateContent REST API)."

    async def generate(self, req: GenerationRequest, context: dict[str, Any] | None = None) -> GenerationResponse:
        key = self.api_key()
        if not key:
            raise ProviderError("GEMINI_API_KEY is not set", kind="infra")
        parts: list[dict[str, Any]] = []
        for img, label in zip(req.images, req.image_labels or [""] * len(req.images)):
            if label:
                parts.append({"text": label})
            parts.append({"inline_data": {"mime_type": "image/png", "data": _b64(img)}})
        parts.append({"text": req.prompt})
        gen: dict[str, Any] = {"maxOutputTokens": self.cfg.max_output_tokens, "temperature": self.cfg.temperature}
        if self.cfg.reasoning:
            gen["thinkingConfig"] = self.cfg.reasoning
        payload: dict[str, Any] = {"contents": [{"role": "user", "parts": parts}], "generationConfig": gen}
        if req.system:
            payload["systemInstruction"] = {"parts": [{"text": req.system}]}
        base = (self.cfg.base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        t0 = time.perf_counter()
        data = await _post(f"{base}/models/{self.cfg.model}:generateContent",
                           {"Content-Type": "application/json", "x-goog-api-key": key}, payload, self.cfg.timeout_s)
        lat = time.perf_counter() - t0
        cands = data.get("candidates") or []
        if not cands:
            raise ProviderError(f"no candidates (promptFeedback={data.get('promptFeedback')})", kind="model")
        text = "".join(p.get("text", "") for p in (cands[0].get("content") or {}).get("parts", []) if not p.get("thought"))
        u = data.get("usageMetadata") or {}
        it = u.get("promptTokenCount")
        ot = (u.get("candidatesTokenCount") or 0) + (u.get("thoughtsTokenCount") or 0) if u else None
        return GenerationResponse(text=text, input_tokens=it, output_tokens=ot, cost_usd=compute_cost(self.cfg, it, ot),
                                  latency_s=lat, provider_model_id=data.get("modelVersion") or self.cfg.model,
                                  raw_finish_reason=cands[0].get("finishReason"))
