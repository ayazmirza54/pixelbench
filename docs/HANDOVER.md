# PixelBench — engineering handover (v0.1.0, 2026-12-11)

## Implemented

- **Generator**: 22 seeded templates (landing ×4, dashboards ×4, mobile ×4, desktop ×3, gaming ×4,
  experimental ×3), L1–L5, difficulty-scaled density; `generate --core`, procedural `--seed/--count`,
  private split, HTML import. Each bundle: reference HTML, screenshots per viewport and per state, hidden DOM
  metadata, components, expected text, functional tests, manifest with seeds and hashes.
- **Renderer/sandbox**: Playwright Chromium, fresh context per render, OS sandbox on, request interception,
  frozen time/randomness/animations, DOM + computed-style extraction, declarative functional tests.
- **Evaluation**: SSIM, LPIPS, layout (text positions, component IoU, edges), color (ΔE2000 + palette),
  typography, responsive, functional; pixel/region/text diagnostics; heatmaps; renormalised weights.
- **Anti-cheat**: static + dynamic + embedded-screenshot checks with reject/warn severities.
- **Providers**: mock (5 behaviours), OpenAI, Anthropic (official SDK, streaming, no silent fallbacks),
  Gemini, OpenRouter (vision check + reported cost), OpenAI-compatible, Ollama, optional LiteLLM.
- **Runner**: 5 modes, concurrency, retries with backoff, infra vs model failure, checkpoint/resume,
  cancellation, per-challenge token/time limits, hard total spending limit, cost estimation, repeats.
- **Storage/API**: SQLite/PostgreSQL, leaderboard with comparability grouping, profiles, compare, exports,
  artifacts, sandboxed preview, settings/keys, admin token.
- **Web app**: Home, Leaderboard, Arena, Challenge library + detail, Runner, Run detail (live logs),
  Model profile, Methodology, Settings; dark/light themes in the ayazmirza.dev visual identity.
- **Ops**: Dockerfile, hardened docker-compose, GitHub Actions CI, docs.

## Architecture

See `docs/adr/0001-architecture.md`. Request flow: React → FastAPI (`pixelbench/api/app.py`) →
`BenchmarkRunner` on a worker thread → provider adapter → `Renderer` → `evaluation.scoring` → SQLAlchemy.

## Setup

See README (local and Docker). Typical first steps:
`pip install -e ".[lpips,anthropic,dev]"`, `playwright install chromium`, `pixelbench generate --core`,
build `apps/web`, `pixelbench serve`, then `pixelbench run -m mock/oracle` to validate.

## Test results (this machine, Windows 11, Python 3.13, Chromium 160)

- `pytest`: **133 passed** (generator determinism ×22 templates, all difficulties, metric validation ladders,
  empty-canvas guard, DOM/typography, anti-cheat, prompt extraction, pricing/authorization guards, end-to-end
  mock pipeline incl. interactive, self-correction, resume, reproducibility, API security checks).
- `vitest`: 5 passed. `tsc -b` clean. Production build OK.
- Full-suite mock validation: see `docs/methodology.md`.
- **Not verified**: the Docker image build (Docker daemon was not running), the GitHub Actions workflow, and any
  real paid model call (none was made: no authorization or spending limit was given).

## Security considerations

- Paid calls require `allow_paid` + hard limit + known price; enforced server-side before each call.
- API keys: env or `data/secrets.json` (git-ignored, chmod 600 where supported); never returned by the API.
- Set `PIXELBENCH_ADMIN_TOKEN` before exposing the server; it binds to 127.0.0.1 by default.
- Untrusted HTML: sandboxed Chromium, no network, opaque origin, CSP + `sandbox` iframe for previews,
  path-traversal-safe artifact serving, private challenges never served.
- Rendering runs in the API process. In production use the compose hardening (non-root, read-only, caps
  dropped, limits) and plan the isolated render worker below.

## Known limitations

Listed in `docs/methodology.md` → Limitations. Additionally:
scores from references rendered on different OSes are not comparable.

## Remaining work / next steps

1. (Done) OpenMono Kinky is bundled at `apps/web/public/fonts/openmono-kinky-regular.woff2`, copied from ayazmirza.dev.
2. Run the first real models (e.g. `anthropic/claude-opus-5-5`) with `--repeats 3 --max-cost N --allow-paid`
   inside the Docker image; reproduce and `pixelbench verify` to seed the verified leaderboard.
3. Network-isolated render worker (separate container, no egress) and a job queue.
4. More multi-viewport and interactive challenges; calibrate difficulty from results.
5. Calibrate weights/constants against human preference data; publish weights-v2.
6. Code-split the web bundle (Recharts) and add Playwright e2e tests for the UI.
