"""Anthropic adapter using the official ``anthropic`` SDK (optional dependency).

Benchmark-integrity choices:
  * Streaming (``messages.stream`` + ``get_final_message``) so large
    ``max_tokens`` never hits HTTP timeouts.
  * No sampling parameters: current Claude models reject ``temperature``;
    the request is recorded as-is.
  * Thinking depth is set with ``output_config.effort`` (from ``reasoning``).
  * Server-side refusal *fallbacks are deliberately not enabled*: a fallback
    would silently score a different model under this model's name. A refusal
    is recorded as a model failure instead, and ``response.model`` is stored.
"""

from __future__ import annotations

import base64
import time
from typing import Any

from pixelbench.schemas import GenerationRequest, GenerationResponse

from .base import Provider, ProviderError, compute_cost


class AnthropicProvider(Provider):
    name = "anthropic"
    key_env = "ANTHROPIC_API_KEY"
    description = "Anthropic Messages API via the official SDK (streaming)."

    def configured(self) -> bool:
        # The SDK can also resolve credentials from an `ant auth login` profile.
        return True

    async def supports_vision(self) -> bool | None:
        return self.cfg.model.startswith("claude-") or None

    async def generate(self, req: GenerationRequest, context: dict[str, Any] | None = None) -> GenerationResponse:
        try:
            import anthropic
        except ImportError as e:
            raise ProviderError("install the 'anthropic' package (pip install anthropic)", kind="infra") from e
        key = self.api_key()
        client = anthropic.AsyncAnthropic(api_key=key, timeout=self.cfg.timeout_s, max_retries=0) if key \
            else anthropic.AsyncAnthropic(timeout=self.cfg.timeout_s, max_retries=0)
        content: list[dict[str, Any]] = []
        for img, label in zip(req.images, req.image_labels or [""] * len(req.images)):
            if label:
                content.append({"type": "text", "text": label})
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                       "data": base64.standard_b64encode(img).decode()}})
        content.append({"type": "text", "text": req.prompt})
        kwargs: dict[str, Any] = {
            "model": self.cfg.model,
            "max_tokens": self.cfg.max_output_tokens,
            "messages": [{"role": "user", "content": content}],
        }
        if req.system:
            kwargs["system"] = req.system
        effort = (self.cfg.reasoning or {}).get("effort")
        if effort:
            kwargs["output_config"] = {"effort": effort}
        t0 = time.perf_counter()
        try:
            async with client.messages.stream(**kwargs) as stream:
                msg = await stream.get_final_message()
        except anthropic.RateLimitError as e:
            raise ProviderError(f"rate limited: {e}", kind="infra", retryable=True, status=429) from e
        except anthropic.APIStatusError as e:
            raise ProviderError(f"HTTP {e.status_code}: {e.message}"[:400], kind="infra",
                                retryable=e.status_code >= 500 or e.status_code in (408, 409), status=e.status_code) from e
        except (anthropic.APIConnectionError, anthropic.APITimeoutError) as e:
            raise ProviderError(f"{type(e).__name__}: {e}", kind="infra", retryable=True) from e
        finally:
            await client.close()
        lat = time.perf_counter() - t0
        if msg.stop_reason == "refusal":
            cat = getattr(getattr(msg, "stop_details", None), "category", None)
            raise ProviderError(f"model refused (category={cat})", kind="model")
        text = "".join(b.text for b in msg.content if b.type == "text")
        it, ot = msg.usage.input_tokens, msg.usage.output_tokens
        return GenerationResponse(text=text, input_tokens=it, output_tokens=ot, cost_usd=compute_cost(self.cfg, it, ot),
                                  latency_s=lat, provider_model_id=msg.model, raw_finish_reason=msg.stop_reason)
