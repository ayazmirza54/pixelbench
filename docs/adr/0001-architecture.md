# ADR 0001 — PixelBench architecture

Status: accepted · 2026-12-11

## Context

PixelBench must evaluate screenshot-to-code models reproducibly, safely and cheaply to operate, with a CLI and a
web UI, and must never present fabricated or mock data as real results.

## Decisions

1. **One Python package, several entry points.** `pixelbench/` holds schemas, generator, sandbox, evaluation,
   providers, runner, storage, API and CLI. The API, CLI and runner share one code path, so a CLI run and a UI run
   produce identical records. The `services/api|runner|renderer` and `packages/ui|shared` folders proposed in the
   brief were not created: with one backend language and one frontend there is nothing to share yet, and empty
   packages add maintenance without value. Splitting the renderer into a network-isolated worker is the first
   planned separation (see HANDOVER).
2. **Playwright + Chromium for both references and candidates.** Same browser, same capture code, same DOM
   extraction on both sides; anything else would bias scores.
3. **Deterministic, seeded generator in Python** (not an LLM) producing self-contained HTML with original SVG
   graphics. Reproducible bit-for-bit; no assets to license or fetch.
4. **DOM-aware metrics in addition to pixels.** Text boxes and computed styles are extracted from both renders, so
   typography and text placement are measured directly instead of inferred from pixels.
5. **Foreground share weighting** (85% foreground / 15% background regardless of area) for every image metric,
   after tests showed per-pixel weights still let empty canvases dominate (blank page SSIM 88.7 → 54).
6. **Direct HTTP adapters, official Anthropic SDK, optional LiteLLM.** LiteLLM is a large dependency and was not
   needed for the required providers; it is supported but not installed by default.
7. **SQLite by default via SQLAlchemy**; PostgreSQL by URL. Results are append-only rows; the leaderboard is
   computed at read time from raw results, grouped by an explicit comparability key
   (model, version, mode, suite, challenge-set hash, benchmark/prompt/scoring versions).
8. **Trust levels on runs** (`mock` / `community` / `verified`). Mock runs are created as `mock` by the runner
   and cannot be promoted; verification is an explicit maintainer action on completed runs.
9. **Runs execute on a worker thread with their own event loop** inside the API process (Playwright needs a
   Proactor loop on Windows and scoring is CPU-bound). Cancellation is thread-safe. A queue/worker split is
   unnecessary at MVP scale.
10. **Visual identity** follows the ayazmirza.dev system: olive-black surfaces, cream ink, sage accent,
    Instrument Serif display type, OpenMono Kinky monospace body, square corners, dot-grid motifs.

## Consequences

- Scores are only comparable within one renderer image (fonts); the Docker build re-renders references.
- The API process runs untrusted code in Chromium; production deployments should use the Docker hardening and
  move rendering to an isolated worker.
