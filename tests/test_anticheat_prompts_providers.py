import asyncio
import base64

import pytest
from PIL import Image

from pixelbench.prompts import extract_html
from pixelbench.providers import ProviderError, make_provider, parse_model, price_for
from pixelbench.providers.base import compute_cost
from pixelbench.providers.mock import degrade
from pixelbench.runner import RunRefused
from pixelbench.runner.engine import BenchmarkRunner, estimate_cost, is_free
from pixelbench.sandbox import dynamic_checks, is_rejected, screenshot_embedding_check, static_checks
from pixelbench.schemas import Limits, ModelConfig, RunRequest


# ------------------------------------------------------------- anti-cheat
def codes(flags):
    return {f.code for f in flags}


def test_static_checks():
    assert "external_resource" in codes(static_checks('<html><img src="https://x.com/a.png"></html>'))
    assert "network_api" in codes(static_checks("<html><script>fetch('/x')</script></html>"))
    assert "reference_access" in codes(static_checks('<html><img src="../benchmarks/public/PB-001/reference-desktop.png"></html>'))
    assert "no_markup" in codes(static_checks("just some prose"))
    assert not static_checks("<!DOCTYPE html><html><body><div>ok</div><svg></svg></body></html>")
    assert is_rejected([f for f in static_checks("plain text")])


def test_screenshot_embedding_detected(public_dir):
    ref_png = public_dir / "PB-001" / "reference-desktop.png"
    ref = Image.open(ref_png)
    b64 = base64.b64encode(ref_png.read_bytes()).decode()
    html = f'<html><body><img src="data:image/png;base64,{b64}"></body></html>'
    flags = screenshot_embedding_check(html, ref)
    assert flags and flags[0].code == "reference_screenshot_embedded" and flags[0].severity == "reject"
    # A legitimately different small image is not flagged.
    other = Image.new("RGB", (300, 200), (10, 200, 30))
    import io
    buf = io.BytesIO()
    other.save(buf, "PNG")
    ok_html = f'<html><body><img src="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}"></body></html>'
    assert not screenshot_embedding_check(ok_html, ref)


def test_dynamic_checks_raster_coverage():
    stats = {"raster": [{"kind": "img", "box": [0, 0, 1440, 900], "raster": True}], "canvases": [], "iframes": 0}
    assert "raster_reconstruction" in codes(dynamic_checks(stats, 1440, 900, n_texts=1, ref_n_texts=40, blocked_requests=[]))
    assert "large_raster_area" in codes(dynamic_checks(stats, 1440, 900, n_texts=40, ref_n_texts=40, blocked_requests=[]))
    svg_only = {"raster": [{"kind": "img", "box": [0, 0, 1440, 900], "raster": False}], "canvases": [], "iframes": 0}
    assert not dynamic_checks(svg_only, 1440, 900, 40, 40, [])
    assert "network_request_blocked" in codes(dynamic_checks({"raster": [], "canvases": []}, 1440, 900, 1, 1, ["https://fonts.example/x.css"]))


# ------------------------------------------------------------- prompt extraction
@pytest.mark.parametrize("text,expect", [
    ("Here you go:\n```html\n<!DOCTYPE html><html><body>A</body></html>\n```\nDone", "<!DOCTYPE html><html><body>A</body></html>"),
    ("```\n<div>B</div>\n```", "<div>B</div>"),
    ("<!DOCTYPE html><html><body>C</body></html>", "<!DOCTYPE html><html><body>C</body></html>"),
    ("I cannot do that.", None),
])
def test_extract_html(text, expect):
    assert extract_html(text) == expect


# ------------------------------------------------------------- providers & cost
def test_parse_model_and_registry():
    cfg = parse_model("openrouter/google/some-vision-model")
    assert cfg.provider == "openrouter" and cfg.model == "google/some-vision-model"
    with pytest.raises(ValueError):
        parse_model("nomodel")
    with pytest.raises(ProviderError):
        make_provider(ModelConfig(provider="nope", model="x"))


def test_pricing_never_guessed():
    assert price_for(ModelConfig(provider="openai", model="some-unknown-model"))[0] is None
    assert compute_cost(ModelConfig(provider="openai", model="some-unknown-model"), 1000, 1000) is None
    cfg = ModelConfig(provider="openai", model="x", price_input_per_mtok=1.0, price_output_per_mtok=2.0)
    assert compute_cost(cfg, 1_000_000, 500_000) == pytest.approx(2.0)


def test_mock_degrade_deterministic_and_graded(public_dir):
    html = (public_dir / "PB-005" / "reference.html").read_text(encoding="utf-8")
    assert degrade(html, 1, 0.4) == degrade(html, 1, 0.4)
    assert degrade(html, 1, 0.0) == html
    assert degrade(html, 1, 0.6) != html


def test_paid_runs_require_authorization_and_limit(public_dir):
    req = RunRequest(model=ModelConfig(provider="openai", model="gpt-x", price_input_per_mtok=1, price_output_per_mtok=1),
                     challenge_ids=["PB-001"])
    with pytest.raises(RunRefused, match="authorization"):
        BenchmarkRunner(req).preflight()
    req.allow_paid = True
    with pytest.raises(RunRefused, match="spending limit"):
        BenchmarkRunner(req).preflight()
    req.limits = Limits(max_total_cost_usd=1.0)
    req.model.price_input_per_mtok = None
    with pytest.raises(RunRefused, match="No price"):
        BenchmarkRunner(req).preflight()


def test_free_detection_and_estimate(public_dir):
    assert is_free(RunRequest(model=ModelConfig(provider="mock", model="oracle")))
    assert is_free(RunRequest(model=ModelConfig(provider="openrouter", model="google/gemma-4-31b-it:free")))
    assert not is_free(RunRequest(model=ModelConfig(provider="openrouter", model="google/gemma-4-31b-it")))
    assert is_free(RunRequest(model=ModelConfig(provider="openai-compatible", model="m", base_url="http://localhost:8000/v1")))
    assert not is_free(RunRequest(model=ModelConfig(provider="openai-compatible", model="m", base_url="https://api.example.com/v1")))
    est = estimate_cost(RunRequest(model=ModelConfig(provider="anthropic", model="claude-opus-5-5"), challenge_ids=["PB-001", "PB-002"]))
    assert est["challenges"] == 2 and est["max_cost_usd"] > 0


def test_anthropic_adapter_without_sdk_credentials_reports_infra_error(monkeypatch):
    """No network call is made when the SDK cannot authenticate; failure is classified as infra."""
    pytest.importorskip("anthropic")
    from pixelbench.providers.anthropic_provider import AnthropicProvider
    from pixelbench.schemas import GenerationRequest

    monkeypatch.setenv("ANTHROPIC_API_KEY", "invalid-test-key")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9")  # closed port: connection refused, nothing sent anywhere
    p = AnthropicProvider(ModelConfig(provider="anthropic", model="claude-opus-5-5", timeout_s=5))
    with pytest.raises(ProviderError) as e:
        asyncio.run(p.generate(GenerationRequest(prompt="hi")))
    assert e.value.kind == "infra"
