import type { ReactNode } from "react";
import { useApi, type Meta } from "../lib/api";
import { METRIC_LABELS, METRIC_ORDER } from "../lib/format";
import { Card, PageHeader } from "../components/ui";

const TOC = [
  ["design", "Benchmark design"], ["pipeline", "Pipeline"], ["modes", "Evaluation modes"], ["scoring", "Scoring"],
  ["metrics", "Metric definitions"], ["anticheat", "Anti-cheating policy"], ["repro", "Reproducibility"], ["prompt", "Standard prompt"],
  ["trust", "Verified vs community vs mock"], ["limits", "Known limitations"],
] as const;

function H({ id, children }: { id: string; children: ReactNode }) {
  return <h2 id={id} className="mb-3 mt-12 scroll-mt-20 text-xl font-semibold tracking-tight first:mt-0">{children}</h2>;
}
function P({ children }: { children: ReactNode }) {
  return <p className="mb-3 leading-relaxed text-muted">{children}</p>;
}
function Code({ children }: { children: ReactNode }) {
  return <code className="rounded bg-surface-3 px-1 py-0.5 font-mono text-[12.5px] text-fg">{children}</code>;
}

export default function Methodology() {
  const { data: meta } = useApi<Meta>("/api/meta");
  return (
    <div>
      <PageHeader kicker="Methodology" title="How PixelBench measures screenshot-to-code"
        sub={meta ? `Benchmark ${meta.benchmark_version} · evaluation engine ${meta.engine_version} · scoring ${meta.scoring_version} · prompt ${meta.prompt_version}` : undefined} />
      <div className="grid gap-10 lg:grid-cols-[200px_minmax(0,760px)]">
        <nav className="hidden lg:block">
          <div className="sticky top-20 flex flex-col gap-1 text-[13px]">
            {TOC.map(([id, l]) => <a key={id} href={`#${id}`} className="rounded px-2 py-1 text-muted hover:bg-surface-2 hover:text-fg">{l}</a>)}
          </div>
        </nav>
        <article className="text-[15px]">
          <H id="design">Benchmark design</H>
          <P>PixelBench asks one question: given only a screenshot, how faithfully can a model rebuild the interface as working HTML, CSS and JavaScript? Challenges are produced by a seeded procedural generator across six categories (landing pages, dashboards, mobile, desktop applications, gaming and experimental interfaces) and five difficulty levels, L1 Basic to L5 Extreme. A seed fully determines palette, typography, spacing, radii, shadows, content and chart data, so every challenge can be regenerated bit-for-bit.</P>
          <P>The <b>public development split</b> (seeds published in <Code>benchmarks/manifests</Code>) is for tuning and inspection. <b>Private evaluation challenges</b> are generated from a secret seed into a git-ignored directory to limit contamination. Models never see reference source, component metadata, expected text or the hidden functional tests — only screenshots and the standard prompt. Hand-made designs can be imported with <Code>pixelbench import</Code>.</P>
          <P>Difficulty labels are the generator's initial classification. They are configurable per challenge and should be recalibrated against observed model performance once enough verified results exist.</P>

          <H id="pipeline">Pipeline</H>
          <ol className="mb-3 list-decimal space-y-1.5 pl-5 text-muted">
            <li>Select a challenge; load its reference screenshot(s), rendered under the standard browser conditions.</li>
            <li>Send the screenshot(s) and the versioned prompt to the model through a provider adapter.</li>
            <li>Extract the single HTML document from the response; run static anti-cheat checks.</li>
            <li>Render it in a fresh, network-less Chromium context; capture full-page screenshots and DOM text boxes with computed styles.</li>
            <li>Run dynamic anti-cheat checks, compute metrics, run functional tests where applicable.</li>
            <li>Persist scores, tokens, cost, latency, artifacts and the environment; aggregate into the leaderboard.</li>
          </ol>

          <H id="modes">Evaluation modes</H>
          <P><b>One-shot</b>: one screenshot, one prompt, no feedback. <b>Self-correction</b>: after each attempt the model receives its own render (never the scores) and may revise its code; 1, 3, 5 or 10 iterations, every iteration's score, time and cost is recorded and the final iteration is scored. <b>Responsive</b>: reference screenshots at each defined viewport are provided and the output is evaluated at all of them. <b>Interactive</b>: state screenshots and a behaviour description are provided; hidden Playwright tests check the behaviour. <b>Budget</b>: self-correction under hard token, cost, time and iteration limits.</P>
          <P>Each mode has its own leaderboard. Results are aggregated only within an identical (mode, suite, challenge set, benchmark version, prompt version, scoring version) combination.</P>

          <H id="scoring">Scoring</H>
          <P>All metrics are normalised to 0–100. The challenge score is a weighted mean over the metrics that apply; when a metric does not apply (e.g. functional accuracy outside interactive mode) or cannot be computed, it is dropped and the remaining weights are renormalised. The applied weights are stored with every result. These weights are an <b>initial experimental configuration</b>, not a validated standard.</P>
          <Card pad={false} className="mb-4">
            <table className="w-full text-sm">
              <thead className="border-b border-line text-xs text-muted"><tr><th className="px-4 py-2 text-left font-medium">Metric</th><th className="px-4 py-2 text-right font-medium">Weight</th><th className="px-4 py-2 text-left font-medium">Applies</th></tr></thead>
              <tbody>
                {METRIC_ORDER.map((m) => (
                  <tr key={m} className="border-b border-line last:border-0">
                    <td className="px-4 py-2">{METRIC_LABELS[m]}</td>
                    <td className="num px-4 py-2 text-right">{meta ? `${(meta.weights[m] * 100).toFixed(0)}%` : "—"}</td>
                    <td className="px-4 py-2 text-muted">{m === "responsive" ? "responsive mode, multi-viewport challenges" : m === "functional" ? "interactive mode" : m === "lpips" && meta && !meta.lpips_available ? "unavailable on this server (no torch)" : "always"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
          <P>Model failures (no HTML, render crash or timeout) and rejected submissions score 0. Infrastructure failures (network errors, rate limits after retries, provider 5xx) are recorded separately and excluded from scores; completion rate is computed over non-infrastructure attempts.</P>

          <H id="metrics">Metric definitions</H>
          <P><b>Foreground weighting.</b> Both screenshots are padded to the same height and downscaled to an 800 px analysis width. A pixel is foreground if it differs from its image's dominant border colour; the union of both foreground masks (dilated) gets weight 1.0, background 0.1. Large empty regions therefore cannot inflate similarity — a blank page scores 12.5 overall on the core suite, the reference itself 100.0.</P>
          <ul className="mb-3 list-disc space-y-2 pl-5 text-muted">
            <li><b className="text-fg">SSIM</b>: Gaussian-window structural similarity on greyscale, foreground-weighted mean of the SSIM map ×100 (clamped at 0). A 4-column tile grid of the same map is reported as region similarity.</li>
            <li><b className="text-fg">LPIPS</b>: AlexNet LPIPS (spatial) at 512 px width, foreground-weighted. Distance d is converted to similarity as <Code>100 × (1 − min(d, {meta?.constants.lpips_dmax ?? 0.7}) / {meta?.constants.lpips_dmax ?? 0.7})</Code>. The cap was chosen so unrelated layouts map to ~0.</li>
            <li><b className="text-fg">Layout</b>: 40% text-position accuracy (matched text boxes, centre distance and size ratio), 30% component-block IoU (connected foreground blocks, area-weighted, penalising spurious blocks), 30% edge F1 (Canny edges with 2 px tolerance).</li>
            <li><b className="text-fg">Color</b>: CIEDE2000 on lightly blurred images restricted to foreground (60%) plus a palette distance between dominant Lab colours (40%), each mapped with <Code>100 × exp(−ΔE / {meta?.constants.delta_e_scale ?? 10})</Code>.</li>
            <li><b className="text-fg">Typography</b>: reference text elements are matched to candidate text by content (ties broken by position). Per match: font size (35%), weight (20%), family class and name (20%), text colour ΔE (15%), line height (10%). Unmatched text counts as 0; importance is √(box area).</li>
            <li><b className="text-fg">Responsive</b>: mean of SSIM, LPIPS and layout at each non-primary viewport.</li>
            <li><b className="text-fg">Functional</b>: pass rate of hidden Playwright tests that locate controls by role/name/visible text (never by the reference's DOM structure).</li>
            <li><b className="text-fg">Diagnostics</b> (not weighted): pixel similarity, text-content F1, component counts, palette ΔE, height ratio, a difference heatmap and a list of missing/misplaced/mis-styled text.</li>
          </ul>
          <P>The engine is validated in the test suite: identical images score 100 on every metric; progressively stronger seeded degradations score monotonically lower; blank and text-only pages score low; embedded screenshots are rejected.</P>

          <H id="anticheat">Anti-cheating policy</H>
          <P>Submissions are <b>rejected</b> (score 0) when an embedded raster image matches the reference screenshot, when raster images or a canvas cover most of the page while real DOM text is missing, when the output has no markup, or when it references benchmark files or internal APIs. They are <b>flagged</b> (score kept, shown in the arena) for blocked network requests, external URLs, network APIs, large embedded rasters, iframes, navigation overrides and probes of the automation harness. Legitimate inline SVG, charts and illustrations are allowed.</P>
          <P>Generated code runs in a fresh Chromium context per render with Chromium's OS sandbox enabled, every non-<Code>data:</Code> request aborted and recorded, no filesystem origin, service workers blocked and hard time limits. In Docker the process also runs as a non-root user on a read-only filesystem with all Linux capabilities dropped and memory/CPU/PID limits. The container itself needs outbound access to reach model APIs; a fully network-isolated render worker is on the roadmap. API keys, host credentials and the Docker socket are never exposed to generated code. The arena's live preview is served with a restrictive CSP inside a <Code>sandbox="allow-scripts"</Code> iframe.</P>

          <H id="repro">Reproducibility</H>
          <P>Rendering is standardised: pinned Chromium (recorded per run), fixed viewport and device pixel ratio, locale en-US, timezone UTC, a frozen clock, seeded <Code>Math.random</Code>, reduced motion, animations and transitions disabled, fonts awaited, full-page capture capped at 4000 px. Every run stores the model configuration, benchmark/prompt/engine/scoring/generator versions and the renderer environment. Reference screenshots should be regenerated inside the pinned Docker image (<Code>pixelbench generate --core</Code>) before publishing verified results, because system fonts differ across operating systems.</P>
          <P>To reproduce: <Code>docker compose up</Code>, then <Code>pixelbench run --model PROVIDER/MODEL --suite core --repeats 3 --max-cost N --allow-paid</Code>. Model sampling is not deterministic; use several independent runs and report the spread (shown as ± on the leaderboard).</P>

          <H id="prompt">Standard prompt ({meta?.prompt_version})</H>
          {meta && (
            <div className="flex flex-col gap-3">
              {["system", "base", "constraints"].map((k) => (
                <div key={k}>
                  <div className="mb-1 font-mono text-xs text-faint">{k}</div>
                  <pre className="whitespace-pre-wrap rounded-lg border border-line bg-surface p-3 font-mono text-[12.5px] leading-relaxed text-fg">{meta.prompt[k]}</pre>
                </div>
              ))}
              <P>Responsive, interactive and self-correction sections are appended in those modes. Published prompt versions are never edited; changes ship as a new version.</P>
            </div>
          )}

          <H id="trust">Verified vs community vs mock</H>
          <P><b>Verified</b> results come from completed runs that a maintainer has reproduced in the pinned environment and marked with <Code>pixelbench verify RUN_ID</Code>. <b>Unverified</b> (community) results are everything else run against a real model. <b>Mock</b> results come from deterministic adapters (oracle, degraded, blank, screenshot-cheat, text-only) that validate the harness without calling any model; they can never be verified and are hidden from the leaderboard unless explicitly included. No result is ever fabricated or pre-filled.</P>

          <H id="limits">Known limitations</H>
          <ul className="mb-3 list-disc space-y-1.5 pl-5 text-muted">
            <li>Weights and the LPIPS/ΔE mapping constants are heuristic and not yet calibrated against human judgements.</li>
            <li>SSIM is very sensitive to small global shifts; LPIPS and layout partly compensate, but a 20 px offset costs noticeably more than most people would perceive.</li>
            <li>Reference screenshots depend on installed fonts; scores are only comparable across runs made in the same renderer image.</li>
            <li>The generator's 22 templates cover common patterns; procedural variety within a template is limited to tokens, content and density.</li>
            <li>Only one core challenge has multiple reference viewports, so the responsive leaderboard is thin.</li>
            <li>Functional tests check visible text after interactions; they cannot verify every behavioural nuance.</li>
            <li>Rendering and model calls share one process; there is no separate network-isolated render worker yet. Page-level network access is blocked by request interception, not by the network namespace.</li>
            <li>Token-cost estimates are upper bounds; image-token accounting differs between providers.</li>
          </ul>
        </article>
      </div>
    </div>
  );
}
