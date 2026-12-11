// Typed client for the PixelBench API.
import { useCallback, useEffect, useRef, useState } from "react";

export type Trust = "verified" | "community" | "mock";

export interface Viewport { name: string; width: number; height: number; device_scale_factor: number }
export interface ChallengeState { name: string; description: string; screenshot: string | null }
export interface Challenge {
  id: string; title: string; category: string; difficulty: number; seed: number; split: string; template: string;
  generator_version: string; viewports: Viewport[]; interaction_description: string | null; tags: string[];
  source: string; states: ChallengeState[]; functional_tests: number; text_elements?: number; components: string[];
}

export type MetricKey = "ssim" | "lpips" | "layout" | "color" | "typography" | "responsive" | "functional";
export type Metrics = Partial<Record<MetricKey, number | null>>;

export interface Flag { code: string; severity: "reject" | "warn"; message: string }

export interface ResultBrief {
  id: number; run_id: string; challenge_id: string; category: string; difficulty: number; repeat_idx: number;
  status: "ok" | "model_failure" | "infra_failure" | "rejected"; overall: number | null; metrics: Metrics; flags: Flag[];
  input_tokens: number | null; output_tokens: number | null; cost_usd: number | null; latency_s: number | null;
  total_time_s: number | null; error: string | null; created_at: string; artifacts: Record<string, string>;
}

export interface Mismatch {
  kind: "missing_text" | "typography" | "position"; text: string; ref_box: number[]; cand_box?: number[];
  ref_style?: Record<string, string | number>; cand_style?: Record<string, string | number>;
}
export interface ViewportDetails {
  metrics: Metrics; lpips_distance: number | null; pixel: number; edges: number;
  components: { score: number; ref_blocks: number; cand_blocks: number };
  region: { score: number; grid: number[][]; worst: number };
  color: { score: number; mean_delta_e: number; palette_delta_e: number };
  text_content: { score: number; precision: number | null; recall: number | null };
  text_position: number | null; text_matched: number; ref_texts: number; cand_texts: number; height_ratio: number;
  mismatches: Mismatch[];
}
export interface IterationEntry {
  iteration: number; status: string; overall: number; latency_s: number; input_tokens: number | null;
  output_tokens: number | null; cost_usd: number | null; artifacts?: Record<string, string>; flags?: string[];
}
export interface ResultFull extends ResultBrief {
  details: { viewports?: Record<string, ViewportDetails> }; applied_weights: Record<string, number>;
  functional: { name: string; passed: boolean; detail: string }[]; iterations: IterationEntry[];
  code?: string; response?: string;
  run: { id: string; model_key: string; mode: string; trust: Trust; is_mock: boolean; prompt_version: string;
         scoring_version: string; benchmark_version: string; model_config: Record<string, unknown> };
}

export interface Run {
  id: string; status: string; provider: string; model: string; model_key: string; model_version: string | null;
  provider_model_id: string | null; mode: string; suite: string; challenge_ids: string[]; repeats: number; iterations: number;
  limits: Record<string, number | null>; benchmark_version: string; prompt_version: string; engine_version: string;
  scoring_version: string; generator_version: string; environment: Record<string, unknown>; is_mock: boolean; trust: Trust;
  n_items: number; n_done: number; total_cost_usd: number | null; total_input_tokens: number; total_output_tokens: number;
  error: string | null; created_at: string; finished_at: string | null; model_config: Record<string, unknown>;
  results?: ResultBrief[]; mean_score?: number | null; active?: boolean;
}

export interface LeaderRow {
  rank: number; model_key: string; model_version: string | null; provider: string; model: string; mode: string;
  suite: string; challenge_set_hash: string; benchmark_version: string; prompt_version: string; scoring_version: string; overall: number;
  score_std: number | null; category_scores: Record<string, number>; difficulty_scores: Record<string, number>;
  metrics: Metrics; visual_similarity: number | null; avg_latency_s: number | null; avg_tokens: number | null;
  avg_cost_usd: number | null; completion_rate: number; rejected: number; infra_failures: number;
  n_challenges: number; n_results: number; n_runs: number; run_ids: string[]; trust: Trust; evaluated_at: string;
}

export interface Meta {
  version: string; benchmark_version: string; engine_version: string; prompt_version: string; scoring_version: string;
  weights: Record<MetricKey, number>; categories: Record<string, string>; difficulties: Record<string, string>;
  lpips_available: boolean; lpips_error: string | null; constants: { lpips_dmax: number; delta_e_scale: number };
  prompt: Record<string, string>; modes: string[];
}

export interface ProviderInfo { name: string; description: string; key_env: string | null; configured: boolean; key_present: boolean; is_mock: boolean }
export interface Settings { providers: ProviderInfo[]; mock_models: Record<string, string>; admin_token_required: boolean; max_parallel_runs: number }

/** Read-only snapshot build (vite build --mode static): API GETs are served from /snapshot. */
export const STATIC = import.meta.env.VITE_STATIC === "1";
export const REPO_URL: string = import.meta.env.VITE_REPO_URL ?? "https://github.com";

/** Mirrors pixelbench/api/static_export.py:static_key. */
export function staticKey(path: string, ext = "json"): string {
  const [p, q = ""] = path.replace(/^\/api\//, "").split("?");
  const params = new URLSearchParams(q);
  const sorted = [...params.entries()].sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
  const qs = new URLSearchParams(sorted).toString();
  return `${(p + (qs ? `__${qs}` : "")).replace(/[^A-Za-z0-9._-]/g, "_")}.${ext}`;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

function token(): string | null {
  try { return localStorage.getItem("pb-admin-token"); } catch { return null; }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  if (STATIC) {
    if (init?.method && init.method !== "GET") throw new ApiError(405, "This is a read-only snapshot. Run PixelBench locally to start benchmarks.");
    const res = await fetch(`/snapshot/d/${staticKey(path)}`);
    if (!res.ok) throw new ApiError(res.status, res.status === 404 ? "Not included in this snapshot" : res.statusText);
    return res.json() as Promise<T>;
  }
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const t = token();
  if (t) headers["X-PixelBench-Token"] = t;
  const res = await fetch(path, { ...init, headers: { ...headers, ...(init?.headers as Record<string, string>) } });
  if (!res.ok) {
    let msg = res.statusText;
    try { const j = await res.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j); } catch { /* ignore */ }
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

export const artifactUrl = (rel?: string) =>
  !rel ? undefined : STATIC ? `/snapshot/a/${rel.replace(/\.png$/, ".webp")}` : `/api/artifacts/${rel}`;
export const challengeImage = (id: string, name: string) => (STATIC ? `/snapshot/c/${id}/${name}` : `/api/challenges/${id}/image/${name}`);
export const previewUrl = (id: number) => (STATIC ? `/snapshot/p/${id}.html` : `/api/results/${id}/preview`);
export const exportUrl = (q: string) => {
  const path = `/api/export?${q}`;
  const fmt = new URLSearchParams(q).get("format") ?? "json";
  return STATIC ? `/snapshot/d/${staticKey(path, fmt)}` : path;
};

/** Fetch hook with reload and optional polling. */
export function useApi<T>(path: string | null, pollMs?: number) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(!!path);
  const alive = useRef(true);
  const load = useCallback(async () => {
    if (!path) return;
    try {
      const d = await api<T>(path);
      if (alive.current) { setData(d); setError(null); }
    } catch (e) {
      if (alive.current) setError(e instanceof Error ? e.message : String(e));
    } finally {
      if (alive.current) setLoading(false);
    }
  }, [path]);
  useEffect(() => {
    alive.current = true;
    setLoading(!!path);
    load();
    let t: ReturnType<typeof setInterval> | undefined;
    if (pollMs && !STATIC) t = setInterval(load, pollMs);
    return () => { alive.current = false; if (t) clearInterval(t); };
  }, [load, pollMs, path]);
  return { data, error, loading, reload: load, setData };
}
