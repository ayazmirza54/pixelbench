import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Code2, MonitorPlay, MessageSquareText, TerminalSquare, History, Grid3x3, Flag as FlagIcon, CheckCircle2, XCircle, Play } from "lucide-react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { useApi, artifactUrl, challengeImage, previewUrl, STATIC, type Challenge, type ResultFull, type ResultBrief, type Trust } from "../lib/api";
import { METRIC_LABELS, METRIC_ORDER, fmtCost, fmtSecs, fmtTokens, fmtScore, scoreTone, toneText } from "../lib/format";
import CompareViewer from "../components/CompareViewer";
import { Card, CategoryChip, DifficultyPips, Empty, ErrorNote, KV, Loading, MetricBar, PageHeader, Score, Segmented, Select, StatusBadge, TrustBadge, cx, LinkButton } from "../components/ui";

type CompareRow = ResultBrief & { model_key: string; mode: string; trust: Trust; is_mock: boolean };
type Tab = "code" | "preview" | "response" | "logs" | "iterations" | "models";

export default function Arena() {
  const [params, setParams] = useSearchParams();
  const { data: challenges } = useApi<Challenge[]>("/api/challenges");
  const cid = params.get("challenge") ?? challenges?.[0]?.id ?? null;
  const rid = params.get("result");
  const { data: rows, loading: rowsLoading } = useApi<CompareRow[]>(cid ? `/api/compare?challenge_id=${cid}` : null);
  const selected = rid ?? (rows && rows.length ? String(rows[0].id) : null);
  const { data: res, error: resError } = useApi<ResultFull>(selected ? `/api/results/${selected}` : null);
  const ch = challenges?.find((c) => c.id === cid);
  const [vp, setVp] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("models");

  useEffect(() => setVp(null), [cid]);
  useEffect(() => { if (res) setTab((t) => (t === "models" && rows && rows.length > 1 ? "models" : t === "models" ? "code" : t)); }, [res, rows]);

  const viewports = ch?.viewports ?? [];
  const vpName = vp && viewports.some((v) => v.name === vp) ? vp : viewports[0]?.name;
  const vpObj = viewports.find((v) => v.name === vpName);
  const shotKey = `screenshot-${vpName}`;
  const candSrc = res && res.challenge_id === cid ? artifactUrl(res.artifacts?.[shotKey]) : undefined;
  const heatSrc = res && res.challenge_id === cid ? artifactUrl(res.artifacts?.[`heatmap-${vpName}`]) : undefined;
  const vd = res?.details?.viewports?.[vpName ?? ""];

  const pick = (k: string, v: string | null) => {
    const p = new URLSearchParams(params);
    if (v) p.set(k, v); else p.delete(k);
    if (k === "challenge") p.delete("result");
    setParams(p, { replace: true });
  };

  return (
    <div>
      <PageHeader
        kicker="Comparison arena"
        title={ch ? <span className="flex flex-wrap items-center gap-3">{ch.title} <span className="num text-base font-normal text-faint">{ch.id}</span></span> : "Arena"}
        sub="Inspect a reference interface against model output — pixel by pixel, box by box."
        right={
          <>
            <Select value={cid ?? ""} onChange={(e) => pick("challenge", e.target.value)} aria-label="Challenge">
              {challenges?.map((c) => <option key={c.id} value={c.id}>{c.id} · {c.title}</option>)}
            </Select>
            {viewports.length > 1 && (
              <Segmented value={vpName ?? ""} onChange={(v) => setVp(v)} options={viewports.map((v) => ({ value: v.name, label: `${v.name} ${v.width}` }))} />
            )}
          </>
        }
      />
      {ch && (
        <div className="-mt-5 mb-6 flex flex-wrap items-center gap-3 text-xs text-muted">
          <CategoryChip category={ch.category} /> <DifficultyPips level={ch.difficulty} showLabel />
          <span className="num">{vpObj ? `${vpObj.width}×${vpObj.height} @${vpObj.device_scale_factor}x` : ""}</span>
          {ch.functional_tests > 0 && <span className="rounded bg-accent-soft px-1.5 py-0.5 text-accent">interactive · {ch.functional_tests} tests</span>}
          <Link to={`/challenges/${ch.id}`} className="text-accent hover:underline">Challenge details →</Link>
        </div>
      )}

      {/* model strip */}
      <div className="mb-5 flex gap-2 overflow-x-auto pb-1">
        {rowsLoading && <span className="text-sm text-muted">Loading results…</span>}
        {rows?.map((r) => (
          <button
            key={r.id}
            onClick={() => pick("result", String(r.id))}
            className={cx(
              "flex min-w-[200px] flex-none items-center justify-between gap-3 rounded-lg border px-3 py-2 text-left transition-colors",
              String(r.id) === selected ? "border-accent bg-accent-soft" : "border-line bg-surface hover:border-line-strong",
            )}
          >
            <div className="min-w-0">
              <div className="truncate text-[13px] font-medium">{r.model_key}</div>
              <div className="mt-0.5 flex items-center gap-1.5"><TrustBadge trust={r.trust} /><span className="text-[11px] text-faint">{r.mode}</span></div>
            </div>
            {r.status === "ok" ? <Score value={r.overall} className="text-lg font-semibold" /> : <StatusBadge status={r.status} />}
          </button>
        ))}
        {rows && rows.length === 0 && ch && (
          <div className="flex w-full items-center justify-between gap-4 rounded-lg border border-dashed border-line px-4 py-3 text-sm text-muted">
            No model has been evaluated on this challenge yet. The reference is shown below.
            {!STATIC && <LinkButton to={`/run?challenge=${ch.id}`} variant="primary"><Play size={14} /> Run it</LinkButton>}
          </div>
        )}
      </div>

      {resError && <ErrorNote error={resError} />}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_360px]">
        <div className="min-w-0">
          {ch && vpName ? (
            <CompareViewer
              key={`${cid}-${vpName}-${selected}-${candSrc ? 1 : 0}`}
              refSrc={challengeImage(ch.id, `reference-${vpName}.png`)}
              candSrc={candSrc}
              heatSrc={heatSrc}
              pageWidth={vpObj?.width ?? 1440}
              mismatches={vd?.mismatches ?? []}
              candLabel={res ? `${res.run.model_key}` : "Generated"}
            />
          ) : (
            <Loading />
          )}

          <div className="mt-6">
            <Segmented<Tab>
              value={tab}
              onChange={setTab}
              options={[
                { value: "models", label: <><Grid3x3 size={14} /> All models</> },
                { value: "code", label: <><Code2 size={14} /> Source</> },
                { value: "preview", label: <><MonitorPlay size={14} /> Live preview</> },
                { value: "response", label: <><MessageSquareText size={14} /> Response</> },
                { value: "logs", label: <><TerminalSquare size={14} /> Logs</> },
                { value: "iterations", label: <><History size={14} /> Iterations</> },
              ]}
            />
            <div className="mt-3">
              {tab === "models" && ch && <ModelsGrid ch={ch} vp={vpName!} rows={rows ?? []} selected={selected} onPick={(id) => pick("result", id)} />}
              {tab === "code" && <CodeView code={res?.code} />}
              {tab === "preview" && res && <Preview id={res.id} width={vpObj?.width ?? 1440} height={vpObj?.height ?? 900} />}
              {tab === "response" && <CodeView code={res?.response} plain />}
              {tab === "logs" && res && <Logs res={res} />}
              {tab === "iterations" && res && <Iterations res={res} vp={vpName!} />}
            </div>
          </div>
        </div>

        <aside className="flex flex-col gap-4">{res ? <ScorePanel res={res} vp={vpName!} /> : <Card><div className="text-sm text-muted">Select a model result to see its evaluation breakdown.</div></Card>}</aside>
      </div>
    </div>
  );
}

function ScorePanel({ res, vp }: { res: ResultFull; vp: string }) {
  const vd = res.details?.viewports?.[vp];
  const tone = scoreTone(res.overall);
  return (
    <>
      <Card>
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <Link to={`/model?key=${encodeURIComponent(res.run.model_key)}`} className="block truncate text-[15px] font-semibold hover:text-accent">{res.run.model_key}</Link>
            <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
              <TrustBadge trust={res.run.trust} /><StatusBadge status={res.status} />
              <span className="text-[11px] text-faint">{res.run.mode}</span>
            </div>
          </div>
          <div className="text-right">
            <div className={cx("display text-[56px] leading-none", toneText[tone])}>{fmtScore(res.overall)}</div>
            <div className="mt-1 text-[11px] text-faint">overall / 100</div>
          </div>
        </div>
        {res.run.is_mock && <p className="mt-3 rounded-md bg-warn/10 px-2.5 py-1.5 text-xs text-warn">Mock adapter output — used to validate the harness. Never shown as a verified result.</p>}
        {res.error && <p className="mt-3 rounded-md bg-bad/10 px-2.5 py-1.5 text-xs text-bad">{res.error}</p>}
        <div className="mt-5 flex flex-col gap-3">
          {METRIC_ORDER.map((m) => (
            <MetricBar key={m} label={METRIC_LABELS[m]} value={res.metrics?.[m] ?? null} weight={res.applied_weights?.[m]} sub={res.metrics?.[m] === null || res.metrics?.[m] === undefined ? "n/a" : undefined} />
          ))}
        </div>
      </Card>

      {res.flags.length > 0 && (
        <Card>
          <div className="mb-2 flex items-center gap-2 text-[13px] font-semibold"><FlagIcon size={14} /> Anti-cheat flags</div>
          <ul className="flex flex-col gap-2">
            {res.flags.map((f, i) => (
              <li key={i} className={cx("rounded-md px-2.5 py-1.5 text-xs", f.severity === "reject" ? "bg-bad/10 text-bad" : "bg-warn/10 text-warn")}>
                <span className="font-mono font-semibold">{f.code}</span> — {f.message}
              </li>
            ))}
          </ul>
        </Card>
      )}

      {vd && (
        <Card>
          <div className="mb-2 text-[13px] font-semibold">Diagnostics · {vp}</div>
          <KV k="LPIPS distance" v={vd.lpips_distance ?? "—"} />
          <KV k="Pixel similarity" v={fmtScore(vd.pixel)} />
          <KV k="Edge F1" v={fmtScore(vd.edges)} />
          <KV k="Component IoU" v={`${fmtScore(vd.components?.score)} (${vd.components?.cand_blocks}/${vd.components?.ref_blocks} blocks)`} />
          <KV k="Text position" v={fmtScore(vd.text_position)} />
          <KV k="Text content F1" v={`${fmtScore(vd.text_content?.score)}`} />
          <KV k="Text recall / precision" v={`${vd.text_content?.recall ?? "—"} / ${vd.text_content?.precision ?? "—"}`} />
          <KV k="Texts matched" v={`${vd.text_matched} / ${vd.ref_texts}`} />
          <KV k="Mean ΔE2000 (fg)" v={vd.color?.mean_delta_e} />
          <KV k="Palette ΔE2000" v={vd.color?.palette_delta_e} />
          <KV k="Height ratio" v={vd.height_ratio} />
          {vd.region?.grid && (
            <div className="mt-3">
              <div className="mb-1.5 flex justify-between text-xs text-muted"><span>Region SSIM grid</span><span className="num">worst {fmtScore(vd.region.worst)}</span></div>
              <div className="grid gap-[2px]" style={{ gridTemplateColumns: `repeat(${vd.region.grid[0]?.length ?? 4}, 1fr)` }}>
                {vd.region.grid.flat().map((v, i) => (
                  <div key={i} className="num flex h-6 items-center justify-center rounded-[3px] text-[10px] text-white/90" style={{ background: `color-mix(in srgb, var(--pb-bad) ${100 - v}%, var(--pb-good))`, opacity: 0.85 }} title={`tile ${i}: ${v}`}>
                    {Math.round(v)}
                  </div>
                ))}
              </div>
            </div>
          )}
        </Card>
      )}

      {res.functional.length > 0 && (
        <Card>
          <div className="mb-2 text-[13px] font-semibold">Functional tests</div>
          {res.functional.map((t, i) => (
            <div key={i} className="flex items-start gap-2 border-b border-line py-1.5 text-xs last:border-0">
              {t.passed ? <CheckCircle2 size={14} className="mt-px flex-none text-good" /> : <XCircle size={14} className="mt-px flex-none text-bad" />}
              <div><div>{t.name}</div>{!t.passed && <div className="text-faint">{t.detail}</div>}</div>
            </div>
          ))}
        </Card>
      )}

      <Card>
        <div className="mb-2 text-[13px] font-semibold">Run</div>
        <KV k="Tokens (in / out)" v={`${fmtTokens(res.input_tokens)} / ${fmtTokens(res.output_tokens)}`} />
        <KV k="Cost" v={fmtCost(res.cost_usd)} />
        <KV k="Generation time" v={fmtSecs(res.latency_s)} />
        <KV k="Total time" v={fmtSecs(res.total_time_s)} />
        <KV k="Prompt / scoring" v={`${res.run.prompt_version} · ${res.run.scoring_version}`} />
        <KV k="Run" v={<Link className="text-accent hover:underline" to={`/runs/${res.run_id}`}>{res.run_id}</Link>} />
      </Card>
    </>
  );
}

function ModelsGrid({ ch, vp, rows, selected, onPick }: { ch: Challenge; vp: string; rows: CompareRow[]; selected: string | null; onPick: (id: string) => void }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
      <figure className="overflow-hidden rounded-xl border border-accent/50 bg-surface">
        <div className="checker h-44 overflow-hidden"><img src={challengeImage(ch.id, `reference-${vp}.png`)} alt="Reference" className="w-full" /></div>
        <figcaption className="flex items-center justify-between px-3 py-2 text-[13px]"><span className="font-medium">Reference</span><span className="text-xs text-accent">ground truth</span></figcaption>
      </figure>
      {rows.map((r) => {
        const shot = r.artifacts?.[`screenshot-${vp}`];
        return (
          <button key={r.id} onClick={() => onPick(String(r.id))} className={cx("overflow-hidden rounded-xl border bg-surface text-left transition-colors", String(r.id) === selected ? "border-accent" : "border-line hover:border-line-strong")}>
            <div className="checker h-44 overflow-hidden">
              {shot ? <img src={artifactUrl(shot)} alt={r.model_key} className="w-full" loading="lazy" /> : <div className="flex h-full items-center justify-center text-xs text-faint">{r.status.replace("_", " ")}</div>}
            </div>
            <div className="flex items-center justify-between gap-2 px-3 py-2">
              <div className="min-w-0"><div className="truncate text-[13px] font-medium">{r.model_key}</div><TrustBadge trust={r.trust} /></div>
              <Score value={r.overall} className="text-lg font-semibold" />
            </div>
          </button>
        );
      })}
      {rows.length === 0 && <Empty title="No evaluated models yet">Run any model on this challenge to compare it here.</Empty>}
    </div>
  );
}

function CodeView({ code, plain }: { code?: string; plain?: boolean }) {
  const lines = useMemo(() => (code ?? "").split("\n"), [code]);
  if (!code) return <Empty title="Nothing to show">No source was captured for this result.</Empty>;
  return (
    <div className="max-h-[560px] overflow-auto rounded-xl border border-line bg-surface font-mono text-[12.5px] leading-[1.6]">
      <table className="w-full border-collapse">
        <tbody>
          {lines.map((l, i) => (
            <tr key={i} className="hover:bg-surface-2">
              {!plain && <td className="w-12 select-none border-r border-line px-3 text-right align-top text-faint">{i + 1}</td>}
              <td className="whitespace-pre-wrap break-all px-3 align-top">{l || " "}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Preview({ id, width, height }: { id: number; width: number; height: number }) {
  const [box, setBox] = useState<HTMLDivElement | null>(null);
  const [w, setW] = useState(800);
  useEffect(() => {
    if (!box) return;
    const ro = new ResizeObserver(([e]) => setW(e.contentRect.width));
    ro.observe(box);
    return () => ro.disconnect();
  }, [box]);
  const s = Math.min(1, w / width);
  return (
    <div>
      <p className="mb-2 text-xs text-faint">Rendered live in a sandboxed iframe (scripts allowed, opaque origin, no network). Interact with it to check behaviour.</p>
      <div ref={setBox} className="overflow-hidden rounded-xl border border-line bg-white" style={{ height: height * s }}>
        <iframe
          title="Live sandboxed preview"
          src={previewUrl(id)}
          sandbox="allow-scripts"
          referrerPolicy="no-referrer"
          style={{ width, height, transform: `scale(${s})`, transformOrigin: "0 0", border: 0 }}
        />
      </div>
    </div>
  );
}

function Logs({ res }: { res: ResultFull }) {
  const console = res.artifacts?.console;
  return (
    <div className="rounded-xl border border-line bg-surface p-4 font-mono text-xs leading-relaxed">
      <div className="text-muted">status: {res.status}{res.error ? ` — ${res.error}` : ""}</div>
      {res.iterations.map((it) => (
        <div key={it.iteration} className="text-muted">
          iter {it.iteration}: {it.status} score={fmtScore(it.overall)} in={it.input_tokens ?? "—"} out={it.output_tokens ?? "—"} t={fmtSecs(it.latency_s)}
          {it.flags?.length ? ` flags=${it.flags.join(",")}` : ""}
        </div>
      ))}
      <div className="mt-3 text-faint">— browser console errors —</div>
      <pre className="whitespace-pre-wrap text-bad">{console || "(none)"}</pre>
      <div className="mt-3"><Link to={`/runs/${res.run_id}`} className="text-accent hover:underline">Full run log →</Link></div>
    </div>
  );
}

function Iterations({ res, vp }: { res: ResultFull; vp: string }) {
  if (res.iterations.length <= 1) return <Empty title="Single iteration">This result was produced in one shot. Self-correction and budget modes record every iteration here.</Empty>;
  const data = res.iterations.map((i) => ({ it: `#${i.iteration + 1}`, score: i.overall, cost: i.cost_usd ?? 0, time: i.latency_s }));
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_1fr]">
      <Card>
        <div className="mb-3 text-[13px] font-semibold">Score by iteration</div>
        <div className="h-56">
          <ResponsiveContainer>
            <LineChart data={data} margin={{ left: -16, right: 8, top: 8 }}>
              <CartesianGrid stroke="var(--pb-line)" vertical={false} />
              <XAxis dataKey="it" tick={{ fill: "var(--pb-muted)", fontSize: 12 }} axisLine={false} tickLine={false} />
              <YAxis domain={[0, 100]} tick={{ fill: "var(--pb-muted)", fontSize: 12 }} axisLine={false} tickLine={false} />
              <Tooltip contentStyle={{ background: "var(--pb-surface)", border: "1px solid var(--pb-line)", borderRadius: 8, fontSize: 12 }} />
              <Line dataKey="score" stroke="var(--pb-accent)" strokeWidth={2} dot={{ r: 3 }} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <div className="mt-2 text-xs text-muted">Improvement: <span className="num text-fg">{(res.iterations.at(-1)!.overall - res.iterations[0].overall).toFixed(1)}</span> points</div>
      </Card>
      <div className="grid grid-cols-2 gap-3">
        {res.iterations.map((i) => (
          <div key={i.iteration} className="overflow-hidden rounded-lg border border-line bg-surface">
            <div className="checker h-28 overflow-hidden">{i.artifacts?.[`screenshot-${vp}`] && <img src={artifactUrl(i.artifacts[`screenshot-${vp}`])} alt={`Iteration ${i.iteration + 1}`} className="w-full" />}</div>
            <div className="flex justify-between px-2.5 py-1.5 text-xs"><span className="text-muted">#{i.iteration + 1} · {fmtSecs(i.latency_s)}</span><Score value={i.overall} /></div>
          </div>
        ))}
      </div>
    </div>
  );
}
