import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Square, ShieldCheck } from "lucide-react";
import { api, useApi, STATIC, type Run } from "../lib/api";
import { CATEGORY_LABELS, fmtCost, fmtDateTime, fmtSecs, fmtTokens } from "../lib/format";
import { Button, Card, ErrorNote, KV, Loading, PageHeader, Score, SectionTitle, StatusBadge, TrustBadge, cx } from "../components/ui";

interface LogLine { id: number; ts: string; level: string; message: string }

export default function RunDetail() {
  const { id } = useParams();
  const [poll, setPoll] = useState<number | undefined>(1500);
  const { data: run, error, reload } = useApi<Run>(`/api/runs/${id}`, poll);
  const [logs, setLogs] = useState<LogLine[]>([]);
  const [actionErr, setActionErr] = useState<string | null>(null);
  const after = useRef(0);
  const logBox = useRef<HTMLDivElement>(null);
  const running = run?.status === "running" || run?.status === "queued" || run?.active;

  useEffect(() => {
    if (run && !running) setPoll(undefined);
  }, [run, running]);

  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try {
        const l = await api<LogLine[]>(`/api/runs/${id}/logs?after=${after.current}`);
        if (alive && l.length) {
          after.current = l[l.length - 1].id;
          setLogs((p) => [...p, ...l].slice(-2000));
          requestAnimationFrame(() => logBox.current && (logBox.current.scrollTop = logBox.current.scrollHeight));
        }
      } catch { /* ignore */ }
    };
    tick();
    if (STATIC) return () => { alive = false; };
    const t = setInterval(tick, 1500);
    return () => { alive = false; clearInterval(t); };
  }, [id]);

  if (error) return <ErrorNote error={error} />;
  if (!run) return <Loading />;
  const pct = run.n_items ? Math.round((100 * run.n_done) / run.n_items) : 0;

  const act = async (path: string) => {
    setActionErr(null);
    try { await api(path, { method: "POST" }); reload(); } catch (e) { setActionErr(e instanceof Error ? e.message : String(e)); }
  };

  return (
    <div>
      <PageHeader
        kicker={<span>Run <span className="num">{run.id}</span></span>}
        title={<span className="flex flex-wrap items-center gap-3">{run.model_key} <TrustBadge trust={run.trust} /> <StatusBadge status={run.status} /></span>}
        sub={`${run.mode} · ${run.suite} · ${run.challenge_ids.length} challenges × ${run.repeats} run(s)${run.iterations > 1 ? ` · ${run.iterations} iterations` : ""} · started ${fmtDateTime(run.created_at)}`}
        right={
          <>
            {running && !STATIC && <Button variant="danger" onClick={() => act(`/api/runs/${run.id}/cancel`)}><Square size={13} /> Cancel</Button>}
            {!STATIC && !running && !run.is_mock && run.status === "completed" && run.trust !== "verified" && (
              <Button onClick={() => act(`/api/runs/${run.id}/verify`)} title="Maintainers: mark as verified after reproducing it in the pinned environment"><ShieldCheck size={14} /> Mark verified</Button>
            )}
          </>
        }
      />
      {actionErr && <div className="mb-4"><ErrorNote error={actionErr} /></div>}
      {run.error && <div className="mb-4"><ErrorNote error={run.error} /></div>}

      <div className="mb-6 grid gap-4 md:grid-cols-5">
        <Card><div className="text-xs text-muted">Progress</div><div className="num mt-1 text-2xl font-semibold">{run.n_done}/{run.n_items}</div>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-surface-3"><div className={cx("h-full rounded-full bg-accent transition-all")} style={{ width: `${pct}%` }} /></div></Card>
        <Card><div className="text-xs text-muted">Mean score</div><div className="mt-1 text-2xl font-semibold"><Score value={run.mean_score} /></div></Card>
        <Card><div className="text-xs text-muted">Cost</div><div className="num mt-1 text-2xl font-semibold">{fmtCost(run.total_cost_usd)}</div>{run.limits.max_total_cost_usd != null && <div className="text-xs text-faint">limit ${run.limits.max_total_cost_usd}</div>}</Card>
        <Card><div className="text-xs text-muted">Tokens in / out</div><div className="num mt-1 text-2xl font-semibold">{fmtTokens(run.total_input_tokens)} / {fmtTokens(run.total_output_tokens)}</div></Card>
        <Card><div className="text-xs text-muted">Model id served</div><div className="num mt-1 truncate text-sm">{run.provider_model_id ?? "—"}</div></Card>
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_420px]">
        <div>
          <SectionTitle>Results</SectionTitle>
          <Card pad={false} className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-[13px]">
              <thead className="border-b border-line text-xs text-muted">
                <tr>
                  <th className="px-3 py-2 text-left font-medium">Challenge</th><th className="px-3 py-2 text-left font-medium">Category</th>
                  <th className="px-3 py-2 text-left font-medium">Status</th><th className="px-3 py-2 text-right font-medium">Score</th>
                  <th className="px-3 py-2 text-right font-medium">SSIM</th><th className="px-3 py-2 text-right font-medium">LPIPS</th>
                  <th className="px-3 py-2 text-right font-medium">Time</th><th className="px-3 py-2 text-right font-medium">Cost</th><th className="px-3 py-2 text-left font-medium">Flags</th>
                </tr>
              </thead>
              <tbody>
                {run.results?.map((r) => (
                  <tr key={r.id} className="border-b border-line last:border-0 hover:bg-surface-2">
                    <td className="px-3 py-2"><Link className="hover:text-accent" to={`/arena?challenge=${r.challenge_id}&result=${r.id}`}><span className="num">{r.challenge_id}</span>{run.repeats > 1 && <span className="text-faint"> r{r.repeat_idx}</span>}</Link></td>
                    <td className="px-3 py-2 text-muted">{CATEGORY_LABELS[r.category]} · L{r.difficulty}</td>
                    <td className="px-3 py-2"><StatusBadge status={r.status} /></td>
                    <td className="px-3 py-2 text-right"><Score value={r.overall} className="font-semibold" /></td>
                    <td className="px-3 py-2 text-right"><Score value={r.metrics?.ssim} /></td>
                    <td className="px-3 py-2 text-right"><Score value={r.metrics?.lpips} /></td>
                    <td className="num px-3 py-2 text-right">{fmtSecs(r.total_time_s)}</td>
                    <td className="num px-3 py-2 text-right">{fmtCost(r.cost_usd)}</td>
                    <td className="px-3 py-2 font-mono text-[11px] text-warn">{r.flags.map((f) => f.code).join(", ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!run.results?.length && <div className="px-4 py-6 text-sm text-muted">No results yet.</div>}
          </Card>
        </div>
        <div className="flex flex-col gap-4">
          <div>
            <SectionTitle>Live log</SectionTitle>
            <div ref={logBox} className="h-[340px] overflow-auto rounded-xl border border-line bg-surface p-3 font-mono text-[11.5px] leading-relaxed">
              {logs.map((l) => (
                <div key={l.id} className={cx(l.level === "error" ? "text-bad" : l.level === "warn" ? "text-warn" : "text-muted")}>
                  <span className="text-faint">{l.ts.slice(11, 19)}</span> {l.message}
                </div>
              ))}
              {!logs.length && <span className="text-faint">waiting for log output…</span>}
            </div>
          </div>
          <Card>
            <div className="mb-2 text-[13px] font-semibold">Reproducibility record</div>
            <KV k="Benchmark" v={run.benchmark_version} />
            <KV k="Prompt" v={run.prompt_version} />
            <KV k="Eval engine" v={run.engine_version} />
            <KV k="Scoring" v={run.scoring_version} />
            <KV k="Generator" v={run.generator_version} />
            <KV k="Browser" v={String(run.environment?.browser_version ?? "—")} />
            <KV k="OS" v={String(run.environment?.os ?? "—")} />
            <KV k="Locale / TZ" v={`${run.environment?.locale ?? "—"} / ${run.environment?.timezone ?? "—"}`} />
            <details className="mt-2 text-xs">
              <summary className="cursor-pointer text-muted">Model configuration</summary>
              <pre className="mt-2 overflow-auto rounded-md bg-surface-2 p-2 font-mono text-[11px]">{JSON.stringify(run.model_config, null, 2)}</pre>
            </details>
          </Card>
        </div>
      </div>
    </div>
  );
}
