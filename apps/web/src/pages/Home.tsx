import { Link } from "react-router-dom";
import { ArrowRight, Trophy, Play, ScanEye, Ruler, ShieldCheck, Repeat } from "lucide-react";
import { useApi, artifactUrl, challengeImage, type Challenge, type LeaderRow } from "../lib/api";
import CompareViewer from "../components/CompareViewer";
import { Card, Empty, LinkButton, Score, SectionTitle, Stat, TrustBadge } from "../components/ui";
import { ChallengeCard } from "./Challenges";

interface Stats { runs: number; verified_runs: number; models: number; results: number; challenges: number; categories: number; interactive_challenges: number }

export default function Home() {
  const { data: stats } = useApi<Stats>("/api/stats");
  const { data: verified } = useApi<LeaderRow[]>("/api/leaderboard?mode=one-shot&suite=core");
  const { data: challenges } = useApi<Challenge[]>("/api/challenges");
  const FEATURED = "PB-005";
  const { data: rows } = useApi<CompareRow[]>(`/api/compare?challenge_id=${FEATURED}`);
  const featured = pickFeatured(rows ?? [], FEATURED);
  const featCh = challenges?.find((c) => c.id === featured?.challenge_id);

  return (
    <div className="flex flex-col gap-14">
      <section className="pixel-grid relative -mx-5 -mt-8 overflow-hidden border-b border-line px-5 pb-14 pt-16">
        
        <div className="relative mx-auto max-w-[1440px]">
          <div className="kicker mb-7">Open benchmark · reproducible · no vibes</div>
          <h1 className="display max-w-4xl text-[52px] md:text-[76px]">
            Screenshots in. <em>Interfaces out.</em>
            <br />
            <em>Every pixel counts.</em>
          </h1>
          <p className="mt-7 max-w-2xl text-[15px] leading-[1.65] text-body">
            PixelBench measures how well multimodal models turn a screenshot into a working interface — with deterministic
            renders, quantitative visual metrics, hidden functional tests and anti-cheating checks, not side-by-side impressions.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <LinkButton to="/leaderboard" variant="primary"><Trophy size={15} /> Explore the leaderboard</LinkButton>
            <LinkButton to="/run"><Play size={15} /> Run a benchmark</LinkButton>
            <LinkButton to="/methodology">How scoring works <ArrowRight size={14} /></LinkButton>
          </div>
          <div className="mt-12 grid max-w-3xl grid-cols-2 gap-8 md:grid-cols-4">
            <Stat label="Public challenges" value={stats?.challenges ?? "—"} sub={`${stats?.categories ?? 0} categories · 5 levels`} />
            <Stat label="Interactive" value={stats?.interactive_challenges ?? "—"} sub="with hidden tests" />
            <Stat label="Verified runs" value={stats?.verified_runs ?? "—"} sub={`${stats?.runs ?? 0} runs total`} />
            <Stat label="Scored results" value={stats?.results ?? "—"} sub={`${stats?.models ?? 0} real models`} />
          </div>
        </div>
      </section>

      <section className="grid gap-6 md:grid-cols-4">
        {[
          { icon: ScanEye, t: "Screenshot in, code out", d: "Models get a reference screenshot and a versioned, identical prompt. Nothing else — no source, no metadata, no tests." },
          { icon: Ruler, t: "Measured, not judged", d: "SSIM, LPIPS, layout, colour (ΔE2000), typography and functional tests — foreground-weighted so empty space can't inflate scores." },
          { icon: ShieldCheck, t: "Cheat-resistant", d: "Sandboxed, network-less rendering; embedded screenshots and raster reconstructions are detected and rejected." },
          { icon: Repeat, t: "Reproducible", d: "Seeded challenges, pinned Chromium, frozen time and animations; every run records its full environment." },
        ].map((f) => (
          <div key={f.t}>
            <f.icon size={18} className="text-accent" />
            <div className="display mt-3 text-[24px]">{f.t}</div>
            <p className="mt-2 text-[13px] leading-relaxed text-body">{f.d}</p>
          </div>
        ))}
      </section>

      <section>
        <SectionTitle
          sub={featured ? (featured.trust === "mock" ? "From a mock harness-validation run (not a real model) — run a real model to replace it." : `${featured.model_key} on ${featured.challenge_id}`) : undefined}
          right={featured && <Link to={`/arena?challenge=${featured.challenge_id}&result=${featured.result_id}`} className="text-sm text-accent hover:underline">Open in arena →</Link>}
        >
          Featured comparison
        </SectionTitle>
        {featured && featCh ? (
          <Card>
            <div className="mb-4 flex items-center gap-3">
              <span className="font-medium">{featured.model_key}</span> <TrustBadge trust={featured.trust} />
              <span className="ml-auto text-sm text-muted">score <Score value={featured.score} className="text-base font-semibold" /></span>
            </div>
            <CompareViewer
              refSrc={challengeImage(featCh.id, `reference-${featCh.viewports[0].name}.png`)}
              candSrc={artifactUrl(featured.shot)}
              heatSrc={artifactUrl(featured.heat)}
              pageWidth={featCh.viewports[0].width}
              candLabel={featured.model_key}
            />
          </Card>
        ) : (
          <Empty title="No comparisons yet">Run any model — or a mock adapter — from the <Link to="/run" className="text-accent">runner</Link> to populate the arena.</Empty>
        )}
      </section>

      <section className="grid gap-8 lg:grid-cols-[1fr_1.2fr]">
        <div>
          <SectionTitle right={<Link to="/leaderboard" className="text-sm text-accent hover:underline">Full leaderboard →</Link>}>Latest verified results</SectionTitle>
          {verified && verified.length ? (
            <Card pad={false}>
              {verified.slice(0, 6).map((r, i) => (
                <Link key={r.model_key} to={`/model?key=${encodeURIComponent(r.model_key)}`} className="flex items-center gap-4 border-b border-line px-4 py-3 last:border-0 hover:bg-surface-2">
                  <span className="num w-5 text-faint">{i + 1}</span>
                  <span className="flex-1 truncate font-medium">{r.model_key}</span>
                  <Score value={r.overall} className="text-lg font-semibold" />
                </Link>
              ))}
            </Card>
          ) : (
            <Empty icon={<ShieldCheck size={26} />} title="No verified results yet">
              Verified results come from runs reproduced by maintainers in the pinned environment. Nothing here is pre-filled or simulated.
            </Empty>
          )}
        </div>
        <div>
          <SectionTitle right={<Link to="/challenges" className="text-sm text-accent hover:underline">All challenges →</Link>}>From the challenge library</SectionTitle>
          <div className="grid gap-4 sm:grid-cols-2">
            {challenges?.filter((_, i) => [0, 6, 14, 17].includes(i)).map((c) => <ChallengeCard key={c.id} c={c} compact />)}
          </div>
        </div>
      </section>
    </div>
  );
}

type CompareRow = { id: number; model_key: string; trust: "verified" | "community" | "mock"; status: string; overall: number | null; artifacts: Record<string, string> };

function pickFeatured(rows: CompareRow[], cid: string) {
  // Prefer verified, then unverified real models; fall back to a mock degraded run (clearly labelled). Never the oracle.
  const rank = (r: CompareRow) => (r.trust === "verified" ? 0 : r.trust === "community" ? 1 : r.model_key.includes("degraded") ? 2 : 9);
  const r = [...rows].filter((x) => x.status === "ok" && rank(x) < 9).sort((a, b) => rank(a) - rank(b))[0];
  if (!r) return null;
  return { challenge_id: cid, result_id: r.id, trust: r.trust, model_key: r.model_key, score: r.overall,
           shot: Object.entries(r.artifacts).find(([k]) => k.startsWith("screenshot-"))?.[1],
           heat: Object.entries(r.artifacts).find(([k]) => k.startsWith("heatmap-"))?.[1] };
}
