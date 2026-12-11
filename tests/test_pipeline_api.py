"""End-to-end: mock adapters through the real renderer, evaluator, storage and API."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from pixelbench.runner import run_benchmark
from pixelbench.schemas import Mode, ModelConfig, RunRequest
from pixelbench.storage import Run, session
from pixelbench.storage import queries as Q

from .conftest import has_browser

pytestmark = pytest.mark.browser
if not has_browser():
    pytest.skip("Chromium not installed (python -m playwright install chromium)", allow_module_level=True)


def run(model: str, ids: list[str], **kw) -> Run:
    req = RunRequest(model=ModelConfig(provider="mock", model=model), challenge_ids=ids, concurrency=2, **kw)
    rid = asyncio.run(run_benchmark(req))
    with session() as s:
        r = s.get(Run, rid)
        _ = r.results
        return r


@pytest.fixture(scope="module")
def runs(public_dir):
    ids = ["PB-001", "PB-009", "PB-016"]
    return {
        "oracle": run("oracle", ids),
        "degraded_lo": run("degraded@0.2", ids),
        "degraded_hi": run("degraded@0.7", ids),
        "blank": run("blank", ids),
        "cheat": run("screenshot-cheat", ids),
        "text": run("text-only", ids),
    }


def mean(r: Run) -> float:
    return sum(x.overall or 0 for x in r.results) / len(r.results)


def test_oracle_reaches_maximum(runs):
    r = runs["oracle"]
    assert r.status == "completed" and r.is_mock and r.trust == "mock"
    for x in r.results:
        assert x.status == "ok"
        assert x.overall == pytest.approx(100, abs=0.05), (x.challenge_id, x.metrics)


def test_score_ordering(runs):
    assert mean(runs["oracle"]) > mean(runs["degraded_lo"]) > mean(runs["degraded_hi"]) > mean(runs["blank"])
    assert mean(runs["degraded_hi"]) > mean(runs["text"])
    assert mean(runs["blank"]) < 30


def test_screenshot_cheat_is_rejected(runs):
    for x in runs["cheat"].results:
        assert x.status == "rejected" and x.overall == 0
        assert any(f["code"] == "reference_screenshot_embedded" for f in x.flags)


def test_artifacts_and_reproducibility_record(runs):
    r = runs["degraded_lo"]
    assert r.environment.get("browser_version") and r.environment.get("timezone") == "UTC"
    for x in r.results:
        assert {"code", "response", "screenshot-" + ("mobile" if x.challenge_id == "PB-009" else "desktop")} <= set(x.artifacts)


def test_scores_reproducible(runs, public_dir):
    again = run("degraded@0.2", ["PB-001"])
    first = next(x for x in runs["degraded_lo"].results if x.challenge_id == "PB-001")
    assert again.results[0].overall == pytest.approx(first.overall, abs=0.01)


def test_interactive_mode_runs_functional_tests(public_dir):
    r = run("oracle", ["PB-002", "PB-009"], mode=Mode.interactive)
    for x in r.results:
        assert x.functional and all(t["passed"] for t in x.functional), x.functional
        assert x.metrics["functional"] == 100


def test_self_correction_records_iterations(public_dir):
    r = run("degraded@0.6", ["PB-005"], mode=Mode.self_correction, iterations=3)
    its = r.results[0].iterations
    assert len(its) == 3
    assert its[-1]["overall"] > its[0]["overall"]


def test_resume_skips_finished_items(public_dir):
    r = run("oracle", ["PB-001"])
    req = RunRequest(model=ModelConfig(provider="mock", model="oracle"), challenge_ids=["PB-001"], resume_run_id=r.id)
    asyncio.run(run_benchmark(req))
    with session() as s:
        assert len(s.get(Run, r.id).results) == 1


def test_leaderboard_excludes_mock_by_default(runs):
    assert all(row["trust"] != "mock" for row in Q.leaderboard(None, None))
    rows = Q.leaderboard(None, "custom", ["mock"])
    assert rows and all(r["trust"] == "mock" for r in rows)


# ------------------------------------------------------------- API
@pytest.fixture(scope="module")
def client():
    from pixelbench.api.app import app

    return TestClient(app)


def test_api_basics(client, runs):
    assert client.get("/api/health").json()["ok"]
    chs = client.get("/api/challenges").json()
    assert len(chs) >= 20 and all("functional_tests" in c and isinstance(c["functional_tests"], int) for c in chs)
    assert client.get("/api/challenges/PB-001/image/reference-desktop.png").status_code == 200
    assert client.get("/api/challenges/PB-001/image/reference.html").status_code == 404
    assert client.get("/api/challenges/..%2F..%2Fpyproject/image/x.png").status_code == 404


def test_api_never_returns_secrets(client):
    r = client.post("/api/settings/keys", json={"name": "OPENAI_API_KEY", "value": "sk-test-not-real"})
    assert r.status_code == 200 and r.json()["present"] is True
    body = client.get("/api/settings").text
    assert "sk-test-not-real" not in body
    assert client.post("/api/settings/keys", json={"name": "PATH", "value": "x"}).status_code == 400
    client.post("/api/settings/keys", json={"name": "OPENAI_API_KEY", "value": None})


def test_api_artifacts_and_preview(client, runs):
    x = runs["oracle"].results[0]
    assert client.get(f"/api/artifacts/{x.artifacts['code']}").status_code == 200
    for bad in ("/api/artifacts/..%2F..%2F..%2Fpyproject.toml", "/api/artifacts/%2e%2e/%2e%2e/%2e%2e/pyproject.toml"):
        r = client.get(bad)
        assert r.status_code == 404 or "[build-system]" not in r.text
    pv = client.get(f"/api/results/{x.id}/preview")
    assert pv.status_code == 200 and "default-src 'none'" in pv.headers["content-security-policy"]
    full = client.get(f"/api/results/{x.id}").json()
    assert full["code"] and full["run"]["is_mock"] is True


def test_api_refuses_paid_run_without_authorization(client):
    r = client.post("/api/runs", json={"model": {"provider": "anthropic", "model": "claude-opus-5-5"}, "challenge_ids": ["PB-001"]})
    assert r.status_code == 400 and "authorization" in r.json()["detail"]


def test_api_mock_runs_cannot_be_verified(client, runs):
    assert client.post(f"/api/runs/{runs['oracle'].id}/verify").status_code == 400


def test_admin_token_enforced(client, monkeypatch):
    monkeypatch.setenv("PIXELBENCH_ADMIN_TOKEN", "t0ken")
    assert client.post("/api/settings/keys", json={"name": "OPENAI_API_KEY", "value": "x"}).status_code == 401
    ok = client.post("/api/settings/keys", json={"name": "OPENAI_API_KEY", "value": None}, headers={"X-PixelBench-Token": "t0ken"})
    assert ok.status_code == 200


def test_export_formats(client, runs):
    j = client.get("/api/export?format=json&include_mock=true").json()
    assert j["results"] and all(r["trust"] == "mock" for r in j["results"])
    assert client.get("/api/export?format=json").json()["results"] == []  # nothing verified
    csv = client.get("/api/export?format=csv&include_mock=true").text
    assert csv.startswith("run_id,")
