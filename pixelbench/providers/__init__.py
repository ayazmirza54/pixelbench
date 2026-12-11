"""Provider registry."""

from __future__ import annotations

import base64
import time
from typing import Any

from pixelbench.schemas import GenerationRequest, GenerationResponse, ModelConfig

from .anthropic_provider import AnthropicProvider
from .claude_code_provider import ClaudeCodeProvider
from .codex_provider import CodexProvider
from .base import Provider, ProviderError, compute_cost, get_secret, price_for, set_secret
from .http_providers import GeminiProvider, OllamaProvider, OpenAICompatibleProvider, OpenAIChatProvider, OpenRouterProvider
from .mock import MOCK_MODELS, MockProvider


class LiteLLMProvider(Provider):
    """Optional universal adapter (pip install litellm). Pin and audit the version you install."""

    name = "litellm"
    description = "Any LiteLLM-supported model id (optional dependency)."

    async def generate(self, req: GenerationRequest, context: dict[str, Any] | None = None) -> GenerationResponse:
        try:
            import litellm
        except ImportError as e:
            raise ProviderError("litellm is not installed", kind="infra") from e
        content: list[dict[str, Any]] = [{"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(i).decode()}} for i in req.images]
        content.append({"type": "text", "text": req.prompt})
        msgs = ([{"role": "system", "content": req.system}] if req.system else []) + [{"role": "user", "content": content}]
        t0 = time.perf_counter()
        try:
            r = await litellm.acompletion(model=self.cfg.model, messages=msgs, max_tokens=self.cfg.max_output_tokens,
                                          temperature=self.cfg.temperature, timeout=self.cfg.timeout_s)
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"litellm: {e}"[:400], kind="infra", retryable=True) from e
        u = getattr(r, "usage", None)
        it, ot = (getattr(u, "prompt_tokens", None), getattr(u, "completion_tokens", None)) if u else (None, None)
        return GenerationResponse(text=r.choices[0].message.content or "", input_tokens=it, output_tokens=ot,
                                  cost_usd=compute_cost(self.cfg, it, ot), latency_s=time.perf_counter() - t0,
                                  provider_model_id=getattr(r, "model", self.cfg.model))

    async def supports_vision(self) -> bool | None:
        try:
            import litellm

            return bool(litellm.supports_vision(model=self.cfg.model))
        except Exception:  # noqa: BLE001
            return None


PROVIDERS: dict[str, type[Provider]] = {
    p.name: p for p in (MockProvider, OpenAIChatProvider, AnthropicProvider, ClaudeCodeProvider, CodexProvider, GeminiProvider, OpenRouterProvider,
                        OpenAICompatibleProvider, OllamaProvider, LiteLLMProvider)
}


def make_provider(cfg: ModelConfig) -> Provider:
    try:
        return PROVIDERS[cfg.provider](cfg)
    except KeyError:
        raise ProviderError(f"unknown provider {cfg.provider!r}; choose from {sorted(PROVIDERS)}", kind="infra") from None


def parse_model(spec: str, **overrides) -> ModelConfig:
    """'provider/model' (e.g. 'anthropic/claude-opus-5-5', 'mock/oracle', 'openrouter/google/gemini-x')."""
    provider, _, model = spec.partition("/")
    if not model:
        raise ValueError("model must be given as provider/model-id")
    return ModelConfig(provider=provider, model=model, **{k: v for k, v in overrides.items() if v is not None})


__all__ = ["MOCK_MODELS", "PROVIDERS", "Provider", "ProviderError", "get_secret", "make_provider", "parse_model", "price_for", "set_secret"]
