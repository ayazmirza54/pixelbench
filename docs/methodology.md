# PixelBench methodology (benchmark core-v1 · engine eval-1.0 · scoring weights-v1 · prompt prompt-v1)

The full, rendered version lives at `/methodology` in the web app. This file is the reference copy.

## Challenges

- Seeded procedural generator (`pixelbench/generators`), 22 templates, 6 categories, difficulty L1–L5.
  A seed fixes palette, typography, spacing, radii, shadows, content and chart data.
- Public development split: `benchmarks/public`, seeds in `benchmarks/manifests/core.json`.
- Private split: `pixelbench generate --seed SECRET --private` → `benchmarks/private` (git-ignored).
- Models receive only screenshots (+ state screenshots and a behaviour description in interactive mode) and the
  versioned prompt (`pixelbench/prompts/prompt-v1.md`). Never reference source, metadata or tests.
- Difficulty labels are initial and configurable; recalibrate against verified results.

## Rendering conditions

Chromium pinned by the Playwright version (recorded per run), OS sandbox enabled (disabled only inside the
hardened container), viewport and DPR from the challenge, locale en-US, timezone UTC, clock frozen at
2025-01-01T12:00Z, seeded `Math.random`, reduced motion, animations/transitions disabled, fonts awaited,
full-page capture capped at 4000 CSS px, 20 s render limit, 2 MB HTML limit, all non-`data:` requests aborted.

## Metrics (0–100)

Images are padded to equal height and analysed at 800 px width. Foreground = pixels that differ (>18 levels) from
the image's dominant border colour; union of both images, dilated. **Weighted means give foreground 85% and
background 15% regardless of area.**

| Metric | Weight | Definition |
|---|---:|---|
| SSIM | 25% | Gaussian SSIM map on greyscale, weighted mean ×100 |
| LPIPS | 25% | AlexNet LPIPS spatial map at 512 px, weighted; `100·(1 − min(d,0.7)/0.7)` |
| Layout | 15% | 0.4 text-position + 0.3 component-block IoU + 0.3 edge F1 (Canny, 2 px tolerance) |
| Color | 10% | 0.6·s(foreground CIEDE2000) + 0.4·s(palette ΔE), `s(ΔE)=100·exp(−ΔE/10)` |
| Typography | 10% | matched text: size 35%, weight 20%, family 20%, colour 15%, line-height 10% |
| Responsive | 10% | mean(SSIM, LPIPS, layout) at non-primary viewports (responsive mode) |
| Functional | 5% | pass rate of hidden Playwright tests (interactive mode) |

Inapplicable/unavailable metrics are dropped and weights renormalised; applied weights are stored per result.
Model failures and rejected submissions score 0; infrastructure failures are excluded.

Validation (tests/test_metrics.py, tests/test_pipeline_api.py): identical → 100; blur/shift/recolour ladders are
monotonic; empty-canvas inflation guarded; oracle → 100.0; degraded 0.2 > 0.7 > blank; screenshot embedding
rejected; repeated scoring is identical.

Observed on the 22-challenge core suite with mock adapters (Windows, Chromium 160, 2026-12-11):
oracle 100.00 · degraded@0.2 86.35 · degraded@0.4 78.14 · degraded@0.7 57.84 · text-only 20.29 · blank 12.46 ·
screenshot-cheat rejected 22/22 · self-correction degraded@0.6 over 3 iterations 92.40 (first iteration ≈ 70).

## Anti-cheating

Reject: embedded image matching the reference (SSIM ≥ 0.8), raster cover > 35% with < 50% of reference text,
canvas cover > 50% with < 30% text, no markup, references to benchmark files/APIs.
Warn: external URLs, network APIs, blocked requests, > 40 KB embedded raster, iframes, meta refresh/base,
automation probes. SVG graphics are allowed.

## Trust

`verified` (maintainer-reproduced, `pixelbench verify`), `community` (unverified real models), `mock`
(never verifiable, hidden by default). Nothing is pre-filled.

## Limitations

Heuristic weights and constants (not calibrated against human judgement); SSIM's shift sensitivity; font
dependence across environments; limited template variety; one responsive challenge; text-based functional
assertions; shared process for rendering and model calls; upper-bound token estimates.
