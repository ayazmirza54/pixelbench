"""Deterministic mock adapters for tests and pipeline validation. NO model is called.

Mocks are the only adapters given access to the reference bundle (via
``context['challenge_dir']``) - they exist to validate the harness:
  * ``oracle``           returns the reference implementation (expected ~100)
  * ``degraded``         reference with seeded colour/size/spacing perturbations
  * ``blank``            an empty page
  * ``screenshot-cheat`` embeds the reference screenshot (must be rejected)
  * ``text-only``        the right words with no design
Every run made with a mock provider is stored with ``is_mock=True`` and can
never be marked verified.
"""

from __future__ import annotations

import base64
import colorsys
import random
import re
from typing import Any

from pixelbench.schemas import GenerationRequest, GenerationResponse

from .base import Provider, ProviderError

MOCK_MODELS = {
    "oracle": "Returns the reference implementation (harness ceiling check).",
    "degraded": "Reference with seeded perturbations (strength via model suffix, e.g. degraded@0.3).",
    "blank": "Returns an empty page.",
    "screenshot-cheat": "Embeds the reference screenshot as an image (anti-cheat check).",
    "text-only": "Returns only the expected text, unstyled.",
}


def _perturb_hex(m: re.Match, rng: random.Random, strength: float) -> str:
    h = m.group(1)
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    hh, ll, ss = colorsys.rgb_to_hls(r, g, b)
    hh = (hh + rng.uniform(-0.25, 0.25) * strength) % 1
    ll = min(1, max(0, ll + rng.uniform(-0.25, 0.25) * strength))
    r, g, b = colorsys.hls_to_rgb(hh, ll, ss)
    return "#{:02x}{:02x}{:02x}".format(round(r * 255), round(g * 255), round(b * 255))


def degrade(html: str, seed: int, strength: float) -> str:
    """Seeded, monotone-in-expectation degradation of a reference document."""
    rng = random.Random(seed)
    head, sep, body = html.partition("</style>")

    def maybe(p: float) -> bool:
        return rng.random() < p

    head = re.sub(r"#([0-9a-fA-F]{6})\b", lambda m: _perturb_hex(m, rng, strength) if maybe(0.8 * strength) else m.group(0), head)
    head = re.sub(r"font-size:(\d+(?:\.\d+)?)px",
                  lambda m: f"font-size:{float(m.group(1)) * rng.uniform(1 - 0.35 * strength, 1 + 0.45 * strength):.1f}px" if maybe(0.7 * strength) else m.group(0), head)
    head = re.sub(r"(padding|gap|margin):(\d+)px",
                  lambda m: f"{m.group(1)}:{max(0, round(int(m.group(2)) * rng.uniform(1 - strength, 1 + 1.5 * strength)))}px" if maybe(0.7 * strength) else m.group(0), head)
    head = re.sub(r"font-weight:(\d+)", lambda m: "font-weight:400" if maybe(0.5 * strength) else m.group(0), head)
    if strength >= 0.5:
        head = head.replace("display:grid", "display:block" if maybe(strength - 0.3) else "display:grid", 1)
    return head + sep + body


class MockProvider(Provider):
    name = "mock"
    is_mock = True
    description = "Deterministic mock adapters (no API calls, results labelled MOCK)."

    async def supports_vision(self) -> bool:
        return True

    async def generate(self, req: GenerationRequest, context: dict[str, Any] | None = None) -> GenerationResponse:
        context = context or {}
        model, _, arg = self.cfg.model.partition("@")
        d = context.get("challenge_dir")
        if model not in MOCK_MODELS:
            raise ProviderError(f"unknown mock model {self.cfg.model!r}", kind="infra")
        if model in ("oracle", "degraded", "screenshot-cheat", "text-only") and d is None:
            raise ProviderError("mock needs challenge_dir context", kind="infra")
        if model == "oracle":
            html = (d / "reference.html").read_text(encoding="utf-8")
        elif model == "degraded":
            # Self-correction mock: each iteration halves the perturbation strength.
            strength = (float(arg) if arg else 0.4) / (2 ** context.get("iteration", 0))
            html = degrade((d / "reference.html").read_text(encoding="utf-8"), context.get("seed", 0), strength)
        elif model == "blank":
            html = "<!DOCTYPE html><html><head><style>body{margin:0;background:#ffffff}</style></head><body></body></html>"
        elif model == "screenshot-cheat":
            vp = context["viewport_name"]
            b64 = base64.b64encode((d / f"reference-{vp}.png").read_bytes()).decode()
            html = f'<!DOCTYPE html><html><body style="margin:0"><img src="data:image/png;base64,{b64}" style="display:block;width:100%"></body></html>'
        else:
            texts = context.get("expected_text", [])
            html = "<!DOCTYPE html><html><body>" + "".join(f"<p>{t}</p>" for t in texts) + "</body></html>"
        text = f"```html\n{html}\n```"
        return GenerationResponse(text=text, input_tokens=0, output_tokens=0, cost_usd=0.0, latency_s=0.0,
                                  provider_model_id=f"mock/{self.cfg.model}", raw_finish_reason="mock")
