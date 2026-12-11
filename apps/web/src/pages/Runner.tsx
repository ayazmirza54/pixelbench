import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams, Link } from "react-router-dom";
import { Play, Calculator, AlertTriangle, ShieldAlert } from "lucide-react";
import { api, useApi, type Challenge, type Run, type Settings } from "../lib/api";
import { CATEGORY_LABELS, fmtCost, fmtDateTime, fmtTokens } from "../lib/format";
import { Button, Card, ErrorNote, Input, PageHeader, Score, SectionTitle, Select, StatusBadge, Toggle, TrustBadge, cx } from "../components/ui";

interface Estimate { challenges: number; items: number; max_input_tokens: number; max_output_tokens: number; max_cost_usd: number | null; price_source: string | null; note: string }

const ITER_OPTIONS = [1, 3, 5, 10];

export default function Runner() {
  const nav = useNavigate();
  const [params] = useSearchParams();
  const { data: settings } = useApi<Settings>("/api/settings");
  const { data: challenges } = useApi<Challenge[]>("/api/challenges");
  const { data: runs } = useApi<Run[]>("/api/runs?limit=12", 4000);

  const [provider, setProvider] = useState("mock");
  const [model, setModel] = useState("oracle");
  const [baseUrl, setBaseUrl] = useState("");
  const [mode, setMode] = useState("one-shot");
  const [iterations, setIterations] = useState(3);
  const [scope, setScope] = useState<"suite" | "category" | "challenges">(params.get("challenge") ? "challenges" : "suite");
  const [category, setCategory] = useState("landing");
  const [picked, setPicked] = useState<string[]>(params.get("challenge") ? [params.get("challenge")!] : []);
  const [repeats, setRepeats] = useState(1);
  const [concurrency, setConcurrency] = useState(2);
  const [maxCost, setMaxCost] = useState(() => localStorage.getItem("pb-default-max-cost") ?? "");
  const [maxTok, setMaxTok] = useState("");
  const [maxSec, setMaxSec] = useState("");
  const [maxOut, setMaxOut] = useState(16000);
  const [effort, setEffort] = useState("");
  const [temperature, setTemperature] = useState(0);
  const [priceIn, setPriceIn] = useState("");
  const [priceOut, setPriceOut] = useState("");
  const [allowPaid, setAllowPaid] = useState(false);
  const [est, setEst] = useState<Estimate | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const prov = settings?.providers.find((p) => p.name === provider);
  const isMock = provider === "mock";
  const free = isMock || provider === "ollama" || (provider === "openai-compatible" && /localhost|127\.0\.0\.1/.test(baseUrl));

  const body = useMemo(() => {
    const num = (s: string) => (s.trim() === "" ? null : Number(s));
    return {
      model: {
        provider, model, base_url: baseUrl || null, temperature, max_output_tokens: maxOut,
        reasoning: effort ? { effort } : null, price_input_per_mtok: num(priceIn), price_output_per_mtok: num(priceOut),
      },
      mode, suite: "core",
      challenge_ids: scope === "challenges" && picked.length ? picked : null,
      category: scope === "category" ? category : null,
      repeats, iterations: mode === "self-correction" || mode === "budget" ? iterations : 1, concurrency,
      limits: { max_total_cost_usd: num(maxCost), max_tokens_per_challenge: num(maxTok), max_seconds_per_challenge: num(maxSec), max_iterations: iterations },
      allow_paid: allowPaid,
    };
  }, [provider, model, baseUrl, temperature, maxOut, effort, priceIn, priceOut, mode, scope, picked, category, repeats, iterations, concurrency, maxCost, maxTok, maxSec, allowPaid]);

  useEffect(() => {
    const t = setTimeout(() => {
      api<Estimate>("/api/estimate", { method: "POST", body: JSON.stringify(body) }).then(setEst).catch(() => setEst(null));
    }, 300);
    return () => clearTimeout(t);
  }, [body]);

  const start = async () => {
    setErr(null);
    setBusy(true);
    try {
      const r = await api<{ run_id: string }>("/api/runs", { method: "POST", body: JSON.stringify(body) });
      nav(`/runs/${r.run_id}`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <PageHeader kicker="Benchmark runner" title="Run a benchmark" sub="Configure a model, choose challenges and an evaluation mode. Paid models require explicit authorization and a hard spending limit." />
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="flex flex-col gap-6">
          <Card>
            <SectionTitle>Model</SectionTitle>
            <div className="grid gap-4 md:grid-cols-3">
              <Select label="Provider" value={provider} onChange={(e) => { setProvider(e.target.value); setModel(e.target.value === "mock" ? "oracle" : ""); }}>
                {settings?.providers.map((p) => <option key={p.name} value={p.name}>{p.name}{p.configured ? "" : " (not configured)"}</option>)}
              </Select>
              {isMock ? (
                <Select label="Mock model" value={model} onChange={(e) => setModel(e.target.value)}>
                  {Object.keys(settings?.mock_models ?? {}).map((m) => <option key={m}>{m}</option>)}
                  <option value="degraded@0.2">degraded@0.2</option>
                  <option value="degraded@0.7">degraded@0.7</option>
                </Select>
              ) : (
                <Input label="Model identifier" value={model} onChange={(e) => setModel(e.target.value)} placeholder="e.g. claude-opus-5-5" />
              )}
              {(provider === "openai-compatible" || provider === "ollama") && <Input label="Base URL" value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} placeholder="http://localhost:11434/v1" />}
            </div>
            {isMock && <p className="mt-3 text-xs text-warn">{settings?.mock_models[model.split("@")[0]]} Mock results are labelled and can never be verified.</p>}
            {prov && !prov.configured && <p className="mt-3 flex items-center gap-1.5 text-xs text-bad"><AlertTriangle size={13} /> {prov.key_env} is not set. Add it in <Link to="/settings" className="underline">Settings</Link>.</p>}
            {!isMock && (
              <div className="mt-4 grid gap-4 md:grid-cols-5">
                <Input label="Max output tokens" type="number" value={maxOut} onChange={(e) => setMaxOut(+e.target.value)} />
                <Input label="Temperature" type="number" step="0.1" value={temperature} onChange={(e) => setTemperature(+e.target.value)} hint={provider === "anthropic" ? "ignored for Claude" : undefined} />
                <Select label="Reasoning effort" value={effort} onChange={(e) => setEffort(e.target.value)}>
                  <option value="">provider default</option>
                  {["low", "medium", "high", "xhigh", "max"].map((x) => <option key={x}>{x}</option>)}
                </Select>
                <Input label="$ / 1M input" value={priceIn} onChange={(e) => setPriceIn(e.target.value)} placeholder="table" />
                <Input label="$ / 1M output" value={priceOut} onChange={(e) => setPriceOut(e.target.value)} placeholder="table" />
              </div>
            )}
          </Card>

          <Card>
            <SectionTitle>Evaluation</SectionTitle>
            <div className="grid gap-4 md:grid-cols-4">
              <Select label="Mode" value={mode} onChange={(e) => setMode(e.target.value)}>
                {["one-shot", "self-correction", "responsive", "interactive", "budget"].map((m) => <option key={m}>{m}</option>)}
              </Select>
              {(mode === "self-correction" || mode === "budget") && (
                <Select label="Iterations" value={iterations} onChange={(e) => setIterations(+e.target.value)}>
                  {ITER_OPTIONS.map((i) => <option key={i} value={i}>{i}</option>)}
                </Select>
              )}
              <Input label="Independent runs" type="number" min={1} max={10} value={repeats} onChange={(e) => setRepeats(+e.target.value)} />
              <Input label="Concurrency" type="number" min={1} max={16} value={concurrency} onChange={(e) => setConcurrency(+e.target.value)} />
            </div>
            <p className="mt-3 text-xs text-faint">
              {mode === "responsive" && "Responsive mode uses only challenges with several reference viewports and scores every viewport."}
              {mode === "interactive" && "Interactive mode uses only challenges with hidden functional tests; models also receive state screenshots and a behaviour description."}
              {mode === "self-correction" && "The model sees its own render after each attempt (never the scores) and may revise its code."}
              {mode === "budget" && "Self-correction under fixed limits: set at least one of the limits below."}
              {mode === "one-shot" && "One screenshot, one standardized prompt, no feedback."}
            </p>
          </Card>

          <Card>
            <SectionTitle>Challenges</SectionTitle>
            <div className="mb-4 flex gap-4 text-sm">
              {(["suite", "category", "challenges"] as const).map((s) => (
                <label key={s} className="flex cursor-pointer items-center gap-2 text-muted">
                  <input type="radio" checked={scope === s} onChange={() => setScope(s)} /> {s === "suite" ? "Full core suite" : s === "category" ? "One category" : "Pick challenges"}
                </label>
              ))}
            </div>
            {scope === "category" && (
              <Select value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Category">
                {Object.entries(CATEGORY_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </Select>
            )}
            {scope === "challenges" && (
              <div className="grid max-h-72 gap-1 overflow-auto sm:grid-cols-2">
                {challenges?.map((c) => (
                  <label key={c.id} className={cx("flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-[13px]", picked.includes(c.id) ? "bg-accent-soft" : "hover:bg-surface-2")}>
                    <input type="checkbox" checked={picked.includes(c.id)} onChange={() => setPicked((p) => (p.includes(c.id) ? p.filter((x) => x !== c.id) : [...p, c.id]))} />
                    <span className="num text-faint">{c.id}</span> <span className="truncate">{c.title}</span>
                  </label>
                ))}
              </div>
            )}
          </Card>

          <Card>
            <SectionTitle>Limits</SectionTitle>
            <div className="grid gap-4 md:grid-cols-3">
              <Input label="Hard spending limit (USD)" value={maxCost} onChange={(e) => setMaxCost(e.target.value)} placeholder={free ? "not needed" : "required"} />
              <Input label="Max tokens / challenge" value={maxTok} onChange={(e) => setMaxTok(e.target.value)} placeholder="none" />
              <Input label="Max seconds / challenge" value={maxSec} onChange={(e) => setMaxSec(e.target.value)} placeholder="none" />
            </div>
          </Card>
        </div>

        <aside className="flex flex-col gap-4 xl:sticky xl:top-20 xl:self-start">
          <Card>
            <div className="mb-3 flex items-center gap-2 text-[13px] font-semibold"><Calculator size={14} /> Cost estimate</div>
            {est ? (
              <>
                <div className="num text-3xl font-semibold">{est.max_cost_usd === null ? "unknown" : fmtCost(est.max_cost_usd)}</div>
                <div className="mt-1 text-xs text-faint">upper bound · {est.price_source ?? "no price configured"}</div>
                <div className="mt-4 grid grid-cols-2 gap-3 text-xs">
                  <div><div className="text-muted">Challenges</div><div className="num text-base">{est.challenges}</div></div>
                  <div><div className="text-muted">Items</div><div className="num text-base">{est.items}</div></div>
                  <div><div className="text-muted">Max input</div><div className="num text-base">{fmtTokens(est.max_input_tokens)}</div></div>
                  <div><div className="text-muted">Max output</div><div className="num text-base">{fmtTokens(est.max_output_tokens)}</div></div>
                </div>
                <p className="mt-3 text-[11px] text-faint">{est.note}</p>
              </>
            ) : (
              <div className="text-sm text-muted">Estimating…</div>
            )}
            {!free && (
              <div className="mt-4 rounded-lg border border-warn/30 bg-warn/10 p-3">
                <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-warn"><ShieldAlert size={14} /> This run calls a paid API</div>
                <Toggle checked={allowPaid} onChange={setAllowPaid} label={<span className="text-xs">I authorize spending up to the hard limit</span>} />
              </div>
            )}
            {err && <div className="mt-4"><ErrorNote error={err} /></div>}
            <Button variant="primary" className="mt-4 w-full" disabled={busy || !model || (!free && (!allowPaid || !maxCost))} onClick={start}>
              <Play size={14} /> {busy ? "Starting…" : "Start run"}
            </Button>
          </Card>

          <Card>
            <div className="mb-2 text-[13px] font-semibold">Recent runs</div>
            {runs?.length === 0 && <div className="text-sm text-muted">No runs yet.</div>}
            {runs?.map((r) => (
              <Link key={r.id} to={`/runs/${r.id}`} className="flex items-center justify-between gap-2 border-b border-line py-2 text-[13px] last:border-0 hover:text-accent">
                <span className="min-w-0">
                  <span className="block truncate">{r.model_key}</span>
                  <span className="flex items-center gap-1.5 text-[11px] text-faint"><TrustBadge trust={r.trust} /> {r.mode} · {fmtDateTime(r.created_at)}</span>
                </span>
                <span className="flex flex-col items-end gap-1">
                  <StatusBadge status={r.status} />
                  <Score value={r.mean_score} className="text-xs" />
                </span>
              </Link>
            ))}
          </Card>
        </aside>
      </div>
    </div>
  );
}
