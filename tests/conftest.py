"""Test configuration: isolate the database and artifacts in a temp dir.

Must run before pixelbench modules are imported (config resolves paths at import).
"""

import os
import shutil
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="pixelbench-test-"))
os.environ["PIXELBENCH_DATA_DIR"] = str(_TMP)
os.environ["PIXELBENCH_PRIVATE_DIR"] = str(_TMP / "private")
os.environ.pop("PIXELBENCH_ADMIN_TOKEN", None)
for k in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY"):
    os.environ.pop(k, None)

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "benchmarks" / "public"


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(_TMP, ignore_errors=True)


@pytest.fixture(scope="session")
def public_dir() -> Path:
    if not (PUBLIC / "PB-001" / "challenge.json").exists():
        pytest.skip("core suite not generated (run: pixelbench generate --core)")
    return PUBLIC


def has_lpips() -> bool:
    from pixelbench.evaluation.image_metrics import lpips_available

    return lpips_available()[0]


def has_browser() -> bool:
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            b = p.chromium.launch()
            b.close()
        return True
    except Exception:  # noqa: BLE001
        return False
