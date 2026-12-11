import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Download, ArrowUpDown, Trophy, Info } from "lucide-react";
import { ScatterChart, Scatter, XAxis, YAxis, ZAxis, CartesianGrid, Tooltip, ResponsiveContainer, BarChart, Bar, Legend } from "recharts";
import { useApi, exportUrl, type LeaderRow } from "../lib/api";
import { CATEGORY_LABELS, SERIES, fmtCost, fmtDate, fmtSecs, fmtTokens, fmtScore } from "../lib/format";
import { Card, Empty, ErrorNote, Loading, PageHeader, Score, Select, Toggle, TrustBadge, cx, SectionTitle } from "../components/ui";

type SortKey = "overall" | "visual" | "layout" | "typography" | "color" | "functional" | "cost" | "latency" | "tokens" | "completion";

const sorters: Record<SortKey, (r: LeaderRow) => number | null> = {
  overall: (r) => r.overall,
  visual: (r) => r.visual_similarity,
  layout: (r) => r.metrics.layout ?? null,
  typography: (r) => r.metrics.typography ?? null,
  color: (r) => r.metrics.color ?? null,
  functional: (r) => r.metrics.functional ?? null,
  cost: (r) => r.avg_cost_usd,
  latency: (r) => r.avg_latency_s,
  tokens: (r) => r.avg_tokens,
  completion: (r) => r.completion_rate,
};

const tip = { background: "var(--pb-surface)", border: "1px solid var(--pb-line)", borderRadius: 8, fontSize: 12, color: "var(--pb-text)" };
const axis = { fill: "var(--pb-muted)", fontSize: 11 };

export default function Leaderboard() {
  const [mode, setMode] = useState("one-shot");
  const [suite, setSuite] = useState("core");
  const [unverified, setUnverified] = useState(true);
  const [mock, setMock] = useState(false);
  const [sort, setSort] = useState<{ k: SortKey; desc: boolean }>({ k: "overall", desc: true });
  const [picked, setPicked] = useState<string[]>([]);
  const q = `/api/leaderboard?mode=${mode}&suite=${suite}&include_unverified=${unverified}&include_mock=${mock}`;
  const { data, error, loading } = useApi<LeaderRow[]>(q);

  const rows = useMemo(() => {
    const r = [...(data ?? [])];
    const f = sorters[sort.k];
    r.sort((a, b) => {
      const x = f(a), y = f(b);
      if (x === null) return 1;
      if (y === null) return -1;
      return sort.desc ? y - x : x - y;
    });
    return r;
  }, [data, sort]);

  const rowKey = (r: LeaderRow) => `${r.model_key}|${r.model_version ?? ""}|${r.challenge_set_hash ?? ""}`;
  const togglePick = (k: string) => setPicked((p) => (p.includes(k) ? p.filter((x) => x !== k) : p.length >= 4 ? p : [...p, k]));
  const pickedRows = rows.filter((r) => picked.includes(rowKey(r)));

  const H = ({ k, children, className }: { k: SortKey; children: React.ReactNode; className?: string }) => (
    <th className={cx("px-3 py-2.5 text-right font-medium", className)}>
      <button className={cx("inline-flex items-center gap-1 hover:text-fg", sort.k === k && "text-fg")} onClick={() => setSort({ k, desc: sort.k === k ? !sort.desc : true })}>
        {children} <ArrowUpDown size={11} className="opacity-50" />
      </button>
    </th>
  );

  return (
    <div>
      <PageHeader
        kicker="Leaderboard"
        title="Which model turns pixels into interfaces best?"
        sub="Models are only ranked against each other within the same evaluation mode, suite, challenge set, prompt and scoring version."
        right={
          <>
            <a href={exportUrl(`format=json&include_unverified=${unverified}&include_mock=${mock}`)} className="inline-flex h-9 items-center gap-2 rounded-lg border border-line bg-surface-2 px-3 text-sm hover:bg-surface-3"><Download size={14} /> JSON</a>
            <a href={exportUrl(`format=csv&include_unverified=${unverified}&include_mock=${mock}`)} className="inline-flex h-9 items-center gap-2 rounded-lg border border-line bg-surface-2 px-3 text-sm hover:bg-surface-3"><Download size={14} /> CSV</a>
          </>
        }
      />

      <div className="mb-5 flex flex-wrap items-end gap-4">
        <Select label="Evaluation mode" value={mode} onChange={(e) => setMode(e.target.value)}>
          {["one-shot", "self-correction", "responsive", "interactive", "budget"].map((m) => <option key={m}>{m}</option>)}
        </Select>
        <Select label="Suite" value={suite} onChange={(e) => setSuite(e.target.value)}>
          <option value="core">core</option>
          <option value="custom">custom selections</option>
        </Select>
        <div className="flex h-9 items-center gap-5">
          <Toggle checked={unverified} onChange={setUnverified} label="Include unverified" />
          <Toggle checked={mock} onChange={setMock} label="Include mock" />
        </div>
      </div>

      {error && <ErrorNote error={error} />}
      {loading && !data ? (
        <Loading />
      ) : rows.length === 0 ? (
        <Empty icon={<Trophy size={28} />} title="No results for this configuration yet">
          The leaderboard only shows real evaluations — nothing is pre-filled. {mock ? "" : "Turn on “Include mock” to see the harness-validation runs, or "}
          <Link to="/run" className="text-accent hover:underline">run a benchmark</Link>.
        </Empty>
      ) : (
        <>
          <Card pad={false} className="overflow-x-auto">
            <table className="w-full min-w-[1180px] text-[13px]">
              <thead className="border-b border-line text-xs text-muted">
                <tr>
                  <th className="w-8 px-3 py-2.5" />
                  <th className="w-10 px-2 py-2.5 text-left font-medium">#</th>
                  <th className="px-3 py-2.5 text-left font-medium">Model</th>
                  <H k="overall">Overall</H>
                  <H k="visual">Visual</H>
                  <H k="layout">Layout</H>
                  <H k="typography">Type</H>
                  <H k="color">Color</H>
                  <H k="functional">Funct.</H>
                  <H k="cost">$/chal.</H>
                  <H k="latency">Time</H>
                  <H k="tokens">Tokens</H>
                  <H k="completion">Done</H>
                  <th className="px-3 py-2.5 text-right font-medium">n · runs</th>
                  <th className="px-3 py-2.5 text-right font-medium">Evaluated</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={rowKey(r)} className="border-b border-line last:border-0 hover:bg-surface-2">
                    <td className="px-3 py-2.5"><input type="checkbox" aria-label={`Compare ${r.model_key}`} checked={picked.includes(rowKey(r))} onChange={() => togglePick(rowKey(r))} /></td>
                    <td className="num px-2 py-2.5 text-faint">{i + 1}</td>
                    <td className="px-3 py-2.5">
                      <div className="flex items-center gap-2">
                        <Link to={`/model?key=${encodeURIComponent(r.model_key)}`} className="font-medium hover:text-accent">{r.model_key}</Link>
                        <TrustBadge trust={r.trust} />
                      </div>
                      <div className="mt-0.5 font-mono text-[11px] text-faint">{r.model_version ?? "unversioned"} · {r.benchmark_version} · {r.prompt_version}</div>
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Score value={r.overall} className="text-[15px] font-semibold" />
                      {r.score_std !== null && <div className="num text-[11px] text-faint">±{r.score_std.toFixed(1)}</div>}
                    </td>
                    <td className="px-3 py-2.5 text-right"><Score value={r.visual_similarity} /></td>
                    <td className="px-3 py-2.5 text-right"><Score value={r.metrics.layout} /></td>
                    <td className="px-3 py-2.5 text-right"><Score value={r.metrics.typography} /></td>
                    <td className="px-3 py-2.5 text-right"><Score value={r.metrics.color} /></td>
                    <td className="px-3 py-2.5 text-right"><Score value={r.metrics.functional} /></td>
                    <td className="num px-3 py-2.5 text-right">{fmtCost(r.avg_cost_usd)}</td>
                    <td className="num px-3 py-2.5 text-right">{fmtSecs(r.avg_latency_s)}</td>
                    <td className="num px-3 py-2.5 text-right">{fmtTokens(r.avg_tokens)}</td>
                    <td className="num px-3 py-2.5 text-right">{(r.completion_rate * 100).toFixed(0)}%{r.rejected > 0 && <div className="text-[11px] text-bad">{r.rejected} rejected</div>}</td>
                    <td className="num px-3 py-2.5 text-right text-muted">{r.n_challenges} · {r.n_runs}</td>
                    <td className="px-3 py-2.5 text-right text-xs text-muted">{fmtDate(r.evaluated_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
          <p className="mt-2 flex items-center gap-1.5 text-xs text-faint"><Info size={12} /> Visual = mean of SSIM and LPIPS similarity. ± is the standard deviation across independent runs. Infrastructure failures are excluded; model failures and rejected submissions score 0.</p>

          {pickedRows.length > 0 && <CompareModels rows={pickedRows} />}

          <div className="mt-8 grid gap-6 lg:grid-cols-2">
            <Card>
              <SectionTitle sub="Average API cost per challenge vs overall score. Up and to the left is better.">Cost vs performance</SectionTitle>
              <ScatterPlot rows={rows.filter((r) => r.avg_cost_usd !== null)} x={(r) => r.avg_cost_usd!} xLabel="$ / challenge" fmt={(v) => fmtCost(v)} />
            </Card>
            <Card>
              <SectionTitle sub="Average generation time per challenge vs overall score.">Speed vs performance</SectionTitle>
              <ScatterPlot rows={rows.filter((r) => r.avg_latency_s !== null)} x={(r) => r.avg_latency_s!} xLabel="seconds / challenge" fmt={(v) => fmtSecs(v)} />
            </Card>
          </div>
        </>
      )}
    </div>
  );
}

function ScatterPlot({ rows, x, xLabel, fmt }: { rows: LeaderRow[]; x: (r: LeaderRow) => number; xLabel: string; fmt: (v: number) => string }) {
  if (!rows.length) return <div className="py-10 text-center text-sm text-faint">No data with known values.</div>;
  return (
    <div className="h-64">
      <ResponsiveContainer>
        <ScatterChart margin={{ top: 10, right: 16, bottom: 18, left: -8 }}>
          <CartesianGrid stroke="var(--pb-line)" />
          <XAxis type="number" dataKey="x" name={xLabel} tick={axis} tickFormatter={fmt} label={{ value: xLabel, position: "insideBottom", offset: -10, fill: "var(--pb-faint)", fontSize: 11 }} />
          <YAxis type="number" dataKey="y" name="score" domain={[0, 100]} tick={axis} />
          <ZAxis range={[90, 90]} />
          <Tooltip contentStyle={tip} cursor={{ strokeDasharray: "3 3" }} formatter={(v: unknown, n: unknown) => [n === "score" ? fmtScore(v as number) : fmt(v as number), String(n)]} labelFormatter={() => ""} />
          {rows.map((r, i) => (
            <Scatter key={r.model_key + i} name={r.model_key} data={[{ x: x(r), y: r.overall }]} fill={SERIES[i % SERIES.length]} />
          ))}
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  );
}

function CompareModels({ rows }: { rows: LeaderRow[] }) {
  const cats = Array.from(new Set(rows.flatMap((r) => Object.keys(r.category_scores))));
  const data = cats.map((c) => ({ cat: CATEGORY_LABELS[c] ?? c, ...Object.fromEntries(rows.map((r) => [r.model_key, r.category_scores[c] ?? null])) }));
  const diffs = ["1", "2", "3", "4", "5"];
  const ddata = diffs.map((d) => ({ d: `L${d}`, ...Object.fromEntries(rows.map((r) => [r.model_key, r.difficulty_scores[d] ?? null])) }));
  return (
    <Card className="mt-6">
      <SectionTitle sub="Selected models (up to 4), by category and difficulty.">Model comparison</SectionTitle>
      <div className="grid gap-6 lg:grid-cols-2">
        {([{ d: data, k: "cat" }, { d: ddata, k: "d" }] as { d: Record<string, unknown>[]; k: string }[]).map((g) => (
          <div key={g.k} className="h-64">
            <ResponsiveContainer>
              <BarChart data={g.d} margin={{ left: -16, right: 8 }}>
                <CartesianGrid stroke="var(--pb-line)" vertical={false} />
                <XAxis dataKey={g.k} tick={axis} axisLine={false} tickLine={false} />
                <YAxis domain={[0, 100]} tick={axis} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={tip} cursor={{ fill: "var(--pb-surface-2)" }} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                {rows.map((r, i) => <Bar key={r.model_key} dataKey={r.model_key} fill={SERIES[i % SERIES.length]} radius={[3, 3, 0, 0]} isAnimationActive={false} />)}
              </BarChart>
            </ResponsiveContainer>
          </div>
        ))}
      </div>
    </Card>
  );
}
