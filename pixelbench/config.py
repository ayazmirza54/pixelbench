"""Runtime configuration resolved from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _path(env: str, default: Path) -> Path:
    v = os.environ.get(env)
    return Path(v).resolve() if v else default


DATA_DIR = _path("PIXELBENCH_DATA_DIR", ROOT / "data")
ARTIFACT_DIR = _path("PIXELBENCH_ARTIFACT_DIR", DATA_DIR / "artifacts")
BENCHMARK_DIR = _path("PIXELBENCH_BENCHMARK_DIR", ROOT / "benchmarks")
PUBLIC_DIR = BENCHMARK_DIR / "public"
# Private evaluation challenges live outside git (see .gitignore).
PRIVATE_DIR = _path("PIXELBENCH_PRIVATE_DIR", BENCHMARK_DIR / "private")
MANIFEST_DIR = BENCHMARK_DIR / "manifests"
SECRETS_FILE = DATA_DIR / "secrets.json"
WEB_DIST = ROOT / "apps" / "web" / "dist"


def database_url() -> str:
    url = os.environ.get("PIXELBENCH_DATABASE_URL")
    if url:
        return url
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{(DATA_DIR / 'pixelbench.db').as_posix()}"
