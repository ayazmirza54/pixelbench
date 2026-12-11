"""Export a read-only static snapshot of the API for hosting the web app without a backend.

Every GET the web app makes is captured through the real FastAPI app (so the JSON
is identical to the live API) and written under ``<out>/`` with a deterministic
file name from :func:`static_key`. Screenshots are re-encoded as WebP to keep the
snapshot small. The web app reads these files when built with ``--mode static``.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

from PIL import Image

from pixelbench.config import ARTIFACT_DIR, PUBLIC_DIR

MODES = ["one-shot", "self-correction", "responsive", "interactive", "budget"]


def static_key(path: str) -> str:
    """'/api/leaderboard?b=1&a=2' -> 'leaderboard__a=2&b=1' (sanitised). Mirrors apps/web/src/lib/api.ts."""
    parts = urlsplit(path)
    p = parts.path
    if p.startswith("/api/"):
        p = p[5:]
    q = urlencode(sorted(parse_qsl(parts.query, keep_blank_values=True)))
    raw = p + ("__" + q if q else "")
    return re.sub(r"[^A-Za-z0-9._-]", "_", raw) + ".json"


def _webp(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    Image.open(src).convert("RGB").save(dst, "WEBP", quality=78, method=5)


def export(out: Path) -> dict[str, int]:
    from fastapi.testclient import TestClient

    from pixelbench.api.app import app

    if out.exists():
        shutil.rmtree(out)
    (out / "d").mkdir(parents=True)
    c = TestClient(app)
    written = {"json": 0, "images": 0, "previews": 0}

    def get(path: str):
        r = c.get(path)
        r.raise_for_status()
        data = r.json()
        (out / "d" / static_key(path)).write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
        written["json"] += 1
        return data

    get("/api/meta")
    get("/api/stats")
    challenges = get("/api/challenges")
    get("/api/runs?limit=12")
    for ch in challenges:
        cid = ch["id"]
        get(f"/api/challenges/{cid}")
        get(f"/api/compare?challenge_id={cid}")
        for f in sorted((PUBLIC_DIR / cid).glob("*.png")):
            dst = out / "c" / cid / f.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dst)
            written["images"] += 1
    model_keys = set()
    for mode in MODES:
        for suite in ("core", "custom"):
            for unv in ("true", "false"):
                for mock in ("true", "false"):
                    rows = get(f"/api/leaderboard?mode={mode}&suite={suite}&include_unverified={unv}&include_mock={mock}")
                    model_keys.update(r["model_key"] for r in rows)
    for fmt in ("json", "csv"):
        for unv in ("true", "false"):
            for mock in ("true", "false"):
                path = f"/api/export?format={fmt}&include_unverified={unv}&include_mock={mock}"
                r = c.get(path)
                (out / "d" / static_key(path).replace(".json", f".{fmt}")).write_bytes(r.content)
    runs = c.get("/api/runs?limit=500").json()
    for run in runs:
        model_keys.add(run["model_key"])
        detail = get(f"/api/runs/{run['id']}")
        get(f"/api/runs/{run['id']}/logs?after=0")
        for res in detail.get("results", []):
            full = get(f"/api/results/{res['id']}")
            rels = [v for k, v in (full.get("artifacts") or {}).items() if k.startswith(("screenshot-", "heatmap-"))]
            for it in full.get("iterations") or []:
                rels += [v for k, v in (it.get("artifacts") or {}).items() if k.startswith("screenshot-")]
            for rel in set(rels):
                src = ARTIFACT_DIR / rel
                if src.exists():
                    _webp(src, out / "a" / Path(rel).with_suffix(".webp"))
                    written["images"] += 1
            if full.get("code"):
                p = out / "p" / f"{res['id']}.html"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(full["code"], encoding="utf-8")
                written["previews"] += 1
    for key in sorted(model_keys):
        get(f"/api/models/profile?{urlencode({'key': key})}")
    (out / "manifest.json").write_text(json.dumps({"snapshot": True, **written}), encoding="utf-8")
    return written
