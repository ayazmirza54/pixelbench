"""PixelBench HTTP API (FastAPI).

Security model:
  * Binds to 127.0.0.1 by default (``pixelbench serve``).
  * If PIXELBENCH_ADMIN_TOKEN is set, every mutating endpoint requires the
    header ``X-PixelBench-Token``. Set it whenever the API is reachable by others.
  * API keys can be written but are never returned (only presence is reported).
  * Only public challenges and run artifacts are served; private challenges,
    reference source of private splits and hidden tests are never exposed.
  * Generated HTML previews are served with a restrictive CSP and are meant to
    be framed with ``sandbox="allow-scripts"`` (opaque origin).
"""

from __future__ import annotations

import asyncio
import io
import json
import os
import threading
import zipfile
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import select

from pixelbench import BENCHMARK_VERSION, EVAL_ENGINE_VERSION, PROMPT_VERSION, __version__
from pixelbench.config import ARTIFACT_DIR, PUBLIC_DIR, WEB_DIST
from pixelbench.evaluation import SCORING_VERSION, WEIGHTS_V1
from pixelbench.generators import load_all, load_challenge
from pixelbench.prompts import sections
from pixelbench.providers import MOCK_MODELS, PROVIDERS, get_secret, price_for, set_secret
from pixelbench.runner import BenchmarkRunner, RunRefused, estimate_cost, request_cancel
from pixelbench.schemas import CATEGORY_LABELS, DIFFICULTY_LABELS, ModelConfig, RunRequest
from pixelbench.storage import Result, Run, session
from pixelbench.storage import queries as Q

app = FastAPI(title="PixelBench API", version=__version__)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o for o in os.environ.get("PIXELBENCH_CORS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o],
    allow_methods=["*"], allow_headers=["*"],
)

MAX_PARALLEL_RUNS = int(os.environ.get("PIXELBENCH_MAX_PARALLEL_RUNS", "2"))
_active: dict[str, threading.Thread] = {}


def require_admin(x_pixelbench_token: str | None = Header(default=None)) -> None:
    token = os.environ.get("PIXELBENCH_ADMIN_TOKEN")
    if token and x_pixelbench_token != token:
        raise HTTPException(401, "missing or invalid X-PixelBench-Token")


def _trust(include_unverified: bool, include_mock: bool) -> list[str]:
    return ["verified"] + (["community"] if include_unverified else []) + (["mock"] if include_mock else [])


# ------------------------------------------------------------------ meta
@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True, "version": __version__}


@app.get("/api/meta")
def meta() -> dict[str, Any]:
    from pixelbench.evaluation.image_metrics import DE_SCALE, LPIPS_DMAX, lpips_available

    ok, err = lpips_available()
    return {
        "version": __version__, "benchmark_version": BENCHMARK_VERSION, "engine_version": EVAL_ENGINE_VERSION,
        "prompt_version": PROMPT_VERSION, "scoring_version": SCORING_VERSION, "weights": WEIGHTS_V1,
        "categories": CATEGORY_LABELS, "difficulties": DIFFICULTY_LABELS, "lpips_available": ok, "lpips_error": err,
        "constants": {"lpips_dmax": LPIPS_DMAX, "delta_e_scale": DE_SCALE},
        "prompt": sections(PROMPT_VERSION), "modes": ["one-shot", "self-correction", "responsive", "interactive", "budget"],
    }


@app.get("/api/stats")
def stats() -> dict[str, Any]:
    chs = load_all("public")
    return Q.stats() | {"challenges": len(chs), "categories": len({c.category for c in chs}),
                        "interactive_challenges": sum(1 for c in chs if c.functional_tests)}


# ------------------------------------------------------------------ challenges
@app.get("/api/challenges")
def challenges() -> list[dict[str, Any]]:
    return [c.public_view() | {"functional_tests": len(c.functional_tests), "text_elements": len(c.expected_text),
                               "components": [m.kind for m in c.components]} for c in load_all("public")]


def _public_challenge(cid: str):
    try:
        ch, d = load_challenge(cid)
    except KeyError:
        raise HTTPException(404, "unknown challenge") from None
    if ch.split != "public" or d.parent.resolve() != PUBLIC_DIR.resolve():
        raise HTTPException(404, "unknown challenge")
    return ch, d


@app.get("/api/challenges/{cid}")
def challenge(cid: str) -> dict[str, Any]:
    ch, _ = _public_challenge(cid)
    return ch.public_view() | {"functional_tests": len(ch.functional_tests), "components": [m.kind for m in ch.components]}


@app.get("/api/challenges/{cid}/image/{name}")
def challenge_image(cid: str, name: str):
    _, d = _public_challenge(cid)
    if not (name.startswith(("reference-", "state-")) and name.endswith(".png") and "/" not in name and "\\" not in name):
        raise HTTPException(404)
    p = d / name
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/api/challenges/{cid}/download")
def challenge_download(cid: str):
    """Public development bundle (includes reference source; never offered for private challenges)."""
    ch, d = _public_challenge(cid)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(d.iterdir()):
            z.write(p, f"{cid}/{p.name}")
    return Response(buf.getvalue(), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{cid}.zip"'})


# ------------------------------------------------------------------ leaderboard / profiles
@app.get("/api/leaderboard")
def leaderboard(mode: str | None = "one-shot", suite: str | None = "core", include_unverified: bool = False,
                include_mock: bool = False) -> list[dict[str, Any]]:
    return Q.leaderboard(mode or None, suite or None, _trust(include_unverified, include_mock))


@app.get("/api/models/profile")
def model_profile(key: str) -> dict[str, Any]:
    return Q.model_profile(key)


@app.get("/api/compare")
def compare(challenge_id: str, include_mock: bool = True) -> list[dict[str, Any]]:
    return Q.compare_challenge(challenge_id, _trust(True, include_mock))


@app.get("/api/export")
def export(format: str = "json", include_unverified: bool = False, include_mock: bool = False):
    rows = Q.export_rows(_trust(include_unverified, include_mock))
    if format == "csv":
        return Response(Q.to_csv(rows), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="pixelbench-results.csv"'})
    return JSONResponse({"benchmark_version": BENCHMARK_VERSION, "scoring_version": SCORING_VERSION, "results": rows},
                        headers={"Content-Disposition": 'attachment; filename="pixelbench-results.json"'})


# ------------------------------------------------------------------ runs
@app.get("/api/runs")
def runs(limit: int = Query(50, le=500), include_mock: bool = True) -> list[dict[str, Any]]:
    with session() as s:
        q = select(Run).order_by(Run.created_at.desc()).limit(limit)
        out = []
        for r in s.scalars(q):
            if r.is_mock and not include_mock:
                continue
            d = Q.run_dict(r, with_results=True)
            d.pop("results")
            out.append(d)
        return out


@app.get("/api/runs/{run_id}")
def run_detail(run_id: str) -> dict[str, Any]:
    with session() as s:
        r = s.get(Run, run_id)
        if r is None:
            raise HTTPException(404)
        d = Q.run_dict(r, with_results=True)
    d["active"] = run_id in _active
    return d


@app.get("/api/runs/{run_id}/logs")
def run_logs(run_id: str, after: int = 0) -> list[dict[str, Any]]:
    return Q.run_logs(run_id, after)


@app.post("/api/estimate")
def estimate(req: RunRequest) -> dict[str, Any]:
    try:
        return estimate_cost(req)
    except KeyError as e:
        raise HTTPException(400, f"unknown challenge or suite: {e}") from None


def _thread_main(runner: BenchmarkRunner) -> None:
    try:
        asyncio.run(runner.execute())
    except RunRefused as e:
        runner.log(f"refused: {e}", "error")
    except Exception as e:  # noqa: BLE001
        runner.log(f"crashed: {type(e).__name__}: {e}", "error")
    finally:
        _active.pop(runner.run_id, None)


@app.post("/api/runs", dependencies=[Depends(require_admin)])
def start_run(req: RunRequest) -> dict[str, Any]:
    if len(_active) >= MAX_PARALLEL_RUNS:
        raise HTTPException(429, f"{MAX_PARALLEL_RUNS} runs already active; wait or cancel one")
    try:
        runner = BenchmarkRunner(req)
        chs = runner.preflight()
    except RunRefused as e:
        raise HTTPException(400, str(e)) from None
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"{type(e).__name__}: {e}") from None
    t = threading.Thread(target=_thread_main, args=(runner,), daemon=True, name=f"run-{runner.run_id}")
    _active[runner.run_id] = t
    t.start()
    return {"run_id": runner.run_id, "challenges": len(chs)}


@app.post("/api/runs/{run_id}/cancel", dependencies=[Depends(require_admin)])
def cancel_run(run_id: str) -> dict[str, Any]:
    return {"cancelled": request_cancel(run_id)}


@app.post("/api/runs/{run_id}/verify", dependencies=[Depends(require_admin)])
def verify_run(run_id: str, revoke: bool = False) -> dict[str, Any]:
    with session() as s:
        r = s.get(Run, run_id)
        if r is None:
            raise HTTPException(404)
        if r.is_mock:
            raise HTTPException(400, "mock runs can never be verified")
        if r.status != "completed" and not revoke:
            raise HTTPException(400, "only completed runs can be verified")
        r.trust = "community" if revoke else "verified"
        s.commit()
        return {"trust": r.trust}


# ------------------------------------------------------------------ results / artifacts
@app.get("/api/results/{rid}")
def result(rid: int) -> dict[str, Any]:
    with session() as s:
        x = s.get(Result, rid)
        if x is None:
            raise HTTPException(404)
        d = Q.result_dict(x)
        r = x.run
        d["run"] = {k: getattr(r, k) for k in ("id", "model_key", "mode", "trust", "is_mock", "prompt_version", "scoring_version", "benchmark_version")}
        d["run"]["model_config"] = r.model_config_json
    for k in ("code", "response"):
        p = d["artifacts"].get(k)
        if p and (ARTIFACT_DIR / p).exists():
            d[k] = (ARTIFACT_DIR / p).read_text(encoding="utf-8", errors="replace")[:400_000]
    return d


def _artifact(rel: str) -> Path:
    p = (ARTIFACT_DIR / rel).resolve()
    if not p.is_relative_to(ARTIFACT_DIR.resolve()) or not p.is_file():
        raise HTTPException(404)
    return p


@app.get("/api/artifacts/{rel:path}")
def artifact(rel: str):
    p = _artifact(rel)
    if p.suffix == ".png":
        return FileResponse(p, media_type="image/png")
    return PlainTextResponse(p.read_text(encoding="utf-8", errors="replace"), headers={"Content-Security-Policy": "default-src 'none'"})


PREVIEW_CSP = ("default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data: blob:; "
               "font-src data:; media-src data:; connect-src 'none'; frame-src 'none'; form-action 'none'; base-uri 'none'")


@app.get("/api/results/{rid}/preview")
def preview(rid: int):
    with session() as s:
        x = s.get(Result, rid)
        if x is None or not (x.artifacts or {}).get("code"):
            raise HTTPException(404)
        rel = x.artifacts["code"]
    html = _artifact(rel).read_text(encoding="utf-8", errors="replace")
    return HTMLResponse(html, headers={"Content-Security-Policy": PREVIEW_CSP + "; sandbox allow-scripts",
                                       "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"})


# ------------------------------------------------------------------ settings
class KeyUpdate(BaseModel):
    name: str
    value: str | None = None


@app.get("/api/settings")
def settings() -> dict[str, Any]:
    provs = []
    for name, cls in PROVIDERS.items():
        p = cls(ModelConfig(provider=name, model="x"))
        provs.append({"name": name, "description": cls.description, "key_env": cls.key_env,
                      "configured": p.configured(), "key_present": bool(cls.key_env and get_secret(cls.key_env)), "is_mock": cls.is_mock})
    return {"providers": provs, "mock_models": MOCK_MODELS, "admin_token_required": bool(os.environ.get("PIXELBENCH_ADMIN_TOKEN")),
            "max_parallel_runs": MAX_PARALLEL_RUNS}


@app.post("/api/settings/keys", dependencies=[Depends(require_admin)])
def set_key(u: KeyUpdate) -> dict[str, Any]:
    allowed = {cls.key_env for cls in PROVIDERS.values() if cls.key_env}
    if u.name not in allowed:
        raise HTTPException(400, f"unknown key name; allowed: {sorted(allowed)}")
    set_secret(u.name, (u.value or "").strip() or None)
    return {"name": u.name, "present": bool(get_secret(u.name))}


@app.get("/api/pricing")
def pricing(provider: str, model: str) -> dict[str, Any]:
    pi, po, src = price_for(ModelConfig(provider=provider, model=model))
    return {"input_per_mtok": pi, "output_per_mtok": po, "source": src}


# ------------------------------------------------------------------ web app
if WEB_DIST.exists():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404)
        f = (WEB_DIST / path).resolve()
        if path and f.is_file() and f.is_relative_to(WEB_DIST.resolve()):
            return FileResponse(f)
        return FileResponse(WEB_DIST / "index.html")
