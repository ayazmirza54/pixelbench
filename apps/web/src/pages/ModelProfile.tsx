import { Link, useSearchParams } from "react-router-dom";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, LineChart, Line } from "recharts";
import { useApi, type LeaderRow, type Run } from "../lib/api";
import { CATEGORY_LABELS, DIFFICULTY_LABELS, METRIC_LABELS, METRIC_ORDER, fmtCost, fmtDateTime, fmtSecs, fmtTokens } from "../lib/format";
import { Card, Empty, ErrorNote, Loading, MetricBar, PageHeader, Score, SectionTitle, Stat, StatusBadge, TrustBadge } from "../components/ui";

interface Profile { model_key: string; groups: LeaderRow[]; history: Run[]; strengths: string[]; weaknesses: string[] }
const tip = { background: "var(--pb-surface)", border: "1px solid var(--pb-line)", borderRadius: 8, fontSize: 12, color: "var(--pb-text)" };
const axis = { fill: "var(--pb-muted)", fontSize: 11 };

export default function ModelProfile() {
  const [p] = useSearchParams();
  const key = p.get("key") ?? "";
  const { data, error, loading } = useApi<Profile>(key ? `/api/models/profile?key=${encodeURIComponent(key)}` : null);
  if (!key) return <Empty title="No model selected">Open a model from the <Link to="/leaderboard" className="text-accent">leaderboard</Link>.</Empty>;
  if (error) return <ErrorNote error={error} />;
  if (loading || !data) return <Loading />;
  const main = [...data.groups].sort((a, b) => (a.mode === "one-shot" ? -1 : 1) - (b.mode === "one-shot" ? -1 : 1) || b.n_results - a.n_results)[0];
  const isMock = key.startsWith("mock/");
  return (
    <div>
      <PageHeader kicker="Model profile" title={<span className="flex items-center gap-3">{key} {main && <TrustBadge trust={main.trust} />}</span>}
        sub={isMock ? "Deterministic mock adapter used to validate the harness — not a real model." : `${data.history.length} run(s) recorded`} />
      {!main ? (
        <Empty title="No completed evaluations">This model has no completed runs yet.</Empty>
      ) : (
        <div className="flex flex-col gap-6">
          <div className="grid gap-4 md:grid-cols-5">
            <Card><Stat label={`Overall · ${main.mode}`} value={<Score value={main.overall} />} sub={main.score_std !== null ? `±${main.score_std} across runs` : "single run"} /></Card>
            <Card><Stat label="Completion rate" value={`${(main.completion_rate * 100).toFixed(0)}%`} sub={`${main.rejected} rejected`} /></Card>
            <Card><Stat label="Avg cost / challenge" value={fmtCost(main.avg_cost_usd)} sub={main.avg_cost_usd ? `${(main.overall / Math.max(main.avg_cost_usd, 1e-6)).toFixed(0)} pts per $` : "cost unknown or free"} /></Card>
            <Card><Stat label="Avg generation time" value={fmtSecs(main.avg_latency_s)} /></Card>
            <Card><Stat label="Avg tokens" value={fmtTokens(main.avg_tokens)} /></Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <Card>
              <SectionTitle>Metric breakdown</SectionTitle>
              <div className="flex flex-col gap-3">{METRIC_ORDER.map((m) => <MetricBar key={m} label={METRIC_LABELS[m]} value={main.metrics[m] ?? null} />)}</div>
            </Card>
            <Card>
              <SectionTitle>By category</SectionTitle>
              <div className="h-60">
                <ResponsiveContainer>
                  <BarChart layout="vertical" data={Object.entries(main.category_scores).map(([k, v]) => ({ k: CATEGORY_LABELS[k] ?? k, v }))} margin={{ left: 12, right: 12 }}>
                    <CartesianGrid stroke="var(--pb-line)" horizontal={false} />
                    <XAxis type="number" domain={[0, 100]} tick={axis} />
                    <YAxis type="category" dataKey="k" tick={axis} width={90} />
                    <Tooltip contentStyle={tip} cursor={{ fill: "var(--pb-surface-2)" }} />
                    <Bar dataKey="v" name="score" fill="var(--pb-accent)" radius={[0, 3, 3, 0]} isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-2 text-xs text-muted">
                Strongest: <span className="text-fg">{data.strengths.map((s) => CATEGORY_LABELS[s]).join(", ") || "—"}</span> · Weakest: <span className="text-fg">{data.weaknesses.map((s) => CATEGORY_LABELS[s]).join(", ") || "—"}</span>
              </div>
            </Card>
            <Card>
              <SectionTitle>By difficulty</SectionTitle>
              <div className="h-60">
                <ResponsiveContainer>
                  <LineChart data={Object.entries(main.difficulty_scores).map(([k, v]) => ({ k: `L${k} ${DIFFICULTY_LABELS[+k]}`, v }))} margin={{ left: -16, right: 12 }}>
                    <CartesianGrid stroke="var(--pb-line)" vertical={false} />
                    <XAxis dataKey="k" tick={axis} />
                    <YAxis domain={[0, 100]} tick={axis} />
                    <Tooltip contentStyle={tip} />
                    <Line dataKey="v" name="score" stroke="var(--pb-accent)" strokeWidth={2} dot={{ r: 3 }} isAnimationActive={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          <Card pad={false}>
            <div className="px-5 pt-5"><SectionTitle>Evaluation configurations</SectionTitle></div>
            <table className="w-full text-[13px]">
              <thead className="border-y border-line text-xs text-muted"><tr>
                <th className="px-5 py-2 text-left font-medium">Mode</th><th className="px-3 py-2 text-left font-medium">Suite</th><th className="px-3 py-2 text-left font-medium">Versions</th>
                <th className="px-3 py-2 text-right font-medium">Score</th><th className="px-3 py-2 text-right font-medium">Challenges</th><th className="px-5 py-2 text-right font-medium">Runs</th></tr></thead>
              <tbody>
                {data.groups.map((g, i) => (
                  <tr key={i} className="border-b border-line last:border-0">
                    <td className="px-5 py-2">{g.mode}</td><td className="px-3 py-2">{g.suite}</td>
                    <td className="px-3 py-2 font-mono text-[11px] text-faint">{g.benchmark_version} · {g.prompt_version} · {g.scoring_version}</td>
                    <td className="px-3 py-2 text-right"><Score value={g.overall} className="font-semibold" /></td>
                    <td className="num px-3 py-2 text-right">{g.n_challenges}</td><td className="num px-5 py-2 text-right">{g.n_runs}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          <div>
            <SectionTitle>History</SectionTitle>
            <Card pad={false}>
              {data.history.map((r) => (
                <Link key={r.id} to={`/runs/${r.id}`} className="flex items-center gap-4 border-b border-line px-5 py-2.5 text-[13px] last:border-0 hover:bg-surface-2">
                  <span className="num text-faint">{r.id}</span><span>{r.mode}</span><span className="text-muted">{r.suite}</span>
                  <span className="text-muted">{fmtDateTime(r.created_at)}</span><span className="ml-auto"><StatusBadge status={r.status} /></span>
                  <Score value={r.mean_score} className="w-12 text-right font-semibold" />
                </Link>
              ))}
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
