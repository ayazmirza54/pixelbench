# PixelBench — Every pixel counts.

An open, reproducible benchmark for **screenshot-to-code**: which multimodal model turns pixels into
production-quality interfaces best? PixelBench measures it with deterministic rendering, quantitative
visual metrics, hidden functional tests and anti-cheating checks — not side-by-side impressions.

```
screenshot ─▶ model ─▶ HTML/CSS/JS ─▶ sandboxed Chromium ─▶ screenshots + DOM ─▶ metrics ─▶ leaderboard / arena
```

## What's in the box

- **22 public challenges** (6 categories × 5 difficulty levels, 5 interactive, 1 responsive) from a
  seeded procedural generator; private evaluation splits from a secret seed.
- **Evaluation engine**: foreground-weighted SSIM, LPIPS (AlexNet), layout (text positions, component
  IoU, edges), color (CIEDE2000 + palette), typography (computed styles), responsive and functional scores,
  plus a difference heatmap and per-element mismatch list.
- **Anti-cheat**: embedded-screenshot detection, raster/canvas reconstruction, external/network access,
  harness probes; network-less, sandboxed rendering.
- **Providers**: OpenAI, Anthropic (official SDK), Google Gemini, OpenRouter, any OpenAI-compatible endpoint,
  Ollama, optional LiteLLM, and deterministic **mock** adapters for testing (always labelled, never verifiable).
- **Modes**: one-shot, self-correction (1/3/5/10 iterations), responsive, interactive, budget.
- **Runner**: async, concurrent, retries, checkpoint/resume, cancellation, cost estimates, hard spending limits.
- **Web app**: leaderboard (cost/speed charts, model comparison, JSON/CSV export), comparison arena
  (side-by-side with synced scroll, before/after slider, opacity/difference overlay, heatmap, mismatch boxes,
  zoom, viewports, source, live sandboxed preview, logs, iteration history), challenge library, runner with live
  logs, model profiles, methodology, settings.

## Quick start (local)

Requirements: Python 3.11+, Node 20+.

```bash
python -m venv .venv && . .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu   # for LPIPS (optional)
pip install -e ".[lpips,anthropic,dev]"
python -m playwright install chromium

pixelbench generate --core          # (re)render the 22 public references on this machine
cd apps/web && npm ci && npm run build && cd ../..
pixelbench serve                    # http://127.0.0.1:8000
```

Frontend development with hot reload: `pixelbench serve` in one terminal, `npm run dev` in `apps/web`
(http://localhost:5173, proxies `/api`).

## Docker

```bash
cp .env.example .env               # add API keys and PIXELBENCH_ADMIN_TOKEN
docker compose up --build          # http://127.0.0.1:8000
```

The image re-renders the reference screenshots at build time so scores are comparable across machines that
use the same image.

## Public snapshot on Vercel

Live: https://pixelbench-weld.vercel.app (read-only; the results shown are mock harness-validation runs).

Vercel can't run the backend (Chromium, PyTorch, long jobs), so the hosted site is a static snapshot:

```bash
pixelbench export-static                 # writes apps/web/public/snapshot (git-ignored)
cd apps/web && npm run deploy:vercel     # static build + vercel deploy --prod (needs `npx vercel login`)
```

## CLI

```bash
pixelbench run --model mock/oracle --suite core                         # free, validates the harness
pixelbench run --model anthropic/claude-opus-5-5 --suite core --max-cost 5 --allow-paid
pixelbench run --model openai/MODEL_ID --challenge PB-001 --max-cost 1 --allow-paid --price-in X --price-out Y
pixelbench run --model MODEL --mode self-correction --iterations 5 --max-cost 10 --allow-paid
pixelbench run --model MODEL --mode interactive --repeats 3 ...
pixelbench run --model MODEL --estimate                                 # cost estimate only
pixelbench run --model MODEL --resume RUN_ID                            # resume an interrupted run
pixelbench compare --models mock/degraded@0.2,mock/degraded@0.6
pixelbench generate --seed 42 --count 20                                # procedural public challenges
pixelbench generate --seed $SECRET --count 50 --private                 # private split (git-ignored)
pixelbench import design.html --id MY-001 --title "My design" --category landing --difficulty 3
pixelbench export --format csv --include-unverified
pixelbench verify RUN_ID                                                # maintainers only; refuses mock runs
pixelbench providers
pixelbench serve
```

Paid runs are refused unless you pass `--allow-paid` **and** a hard `--max-cost`, and a price is known for the
model (shipped table in `pixelbench/providers/pricing.json`, or `--price-in/--price-out`). Costs are never guessed.

## Tests

```bash
pytest -q                        # 133 tests: generator, metrics validation, anti-cheat, providers, end-to-end, API
cd apps/web && npm test          # frontend unit tests
```

## Repository layout

```
pixelbench/            Python package
  schemas/  generators/  sandbox/  evaluation/  providers/  prompts/  runner/  storage/  api/  cli/
apps/web/              React + TypeScript + Vite + Tailwind + Recharts
benchmarks/public/     public development challenges (reference HTML, screenshots, hidden metadata)
benchmarks/manifests/  suite manifests with seeds and hashes
benchmarks/private/    private split (git-ignored)
tests/                 pytest suites
infrastructure/        Dockerfile
docs/                  methodology, ADR, handover
```

## Documentation

- [docs/methodology.md](docs/methodology.md) — scoring formulas, conditions, anti-cheat policy, limitations
- [docs/adr/0001-architecture.md](docs/adr/0001-architecture.md) — architecture decisions and trade-offs
- [docs/HANDOVER.md](docs/HANDOVER.md) — engineering handover

## License

MIT.
