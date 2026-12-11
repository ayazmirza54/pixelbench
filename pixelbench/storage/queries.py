"""Read-side aggregation: leaderboard, model profiles, exports.

Comparability rule: results are only aggregated together when they share mode,
suite, challenge set, benchmark version, prompt version and scoring version.
Infrastructure failures are excluded from scores; model failures and rejected
submissions count as 0.
"""

from __future__ import annotations

import csv
import io
import statistics
from collections import defaultdict
from typing import Any, Iterable

from sqlalchemy import select

from .db import Result, Run, RunLog, session

METRICS = ["ssim", "lpips", "layout", "color", "typography", "responsive", "functional"]


def run_dict(r: Run, with_results: bool = False) -> dict[str, Any]:
    d = {c: getattr(r, c) for c in (
        "id", "status", "provider", "model", "model_key", "model_version", "provider_model_id", "mode", "suite",
        "challenge_ids", "repeats", "iterations", "limits", "benchmark_version", "prompt_version", "engine_version",
        "scoring_version", "generator_version", "environment", "is_mock", "trust", "n_items", "n_done",
        "total_cost_usd", "total_input_tokens", "total_output_tokens", "error", "challenge_set_hash")}
    d["model_config"] = r.model_config_json
    d["created_at"] = r.created_at.isoformat() + "Z" if r.created_at else None
    d["finished_at"] = r.finished_at.isoformat() + "Z" if r.finished_at else None
    if with_results:
        d["results"] = [result_dict(x, brief=True) for x in sorted(r.results, key=lambda x: (x.challenge_id, x.repeat_idx))]
        scored = [x.overall for x in r.results if x.status != "infra_failure" and x.overall is not None]
        d["mean_score"] = round(statistics.fmean(scored), 2) if scored else None
    return d


def result_dict(x: Result, brief: bool = False) -> dict[str, Any]:
    d = {c: getattr(x, c) for c in (
        "id", "run_id", "challenge_id", "category", "difficulty", "repeat_idx", "status", "overall", "metrics",
        "flags", "input_tokens", "output_tokens", "cost_usd", "latency_s", "total_time_s", "error")}
    d["created_at"] = x.created_at.isoformat() + "Z" if x.created_at else None
    if not brief:
        d.update(details=x.details, applied_weights=x.applied_weights, functional=x.functional,
                 iterations=x.iterations, artifacts=x.artifacts)
    else:
        d["artifacts"] = {k: v for k, v in (x.artifacts or {}).items() if k.startswith(("screenshot", "heatmap"))}
    return d


def _group_key(r: Run) -> tuple:
    return (r.model_key, r.model_version or "", r.mode, r.suite, r.challenge_set_hash, r.benchmark_version,
            r.prompt_version, r.scoring_version)


def _mean(xs: Iterable[float | None]) -> float | None:
    v = [x for x in xs if x is not None]
    return round(statistics.fmean(v), 2) if v else None


def leaderboard(mode: str | None = None, suite: str | None = None, trust: Iterable[str] = ("verified",)) -> list[dict[str, Any]]:
    trust = set(trust)
    with session() as s:
        q = select(Run).where(Run.status.in_(["completed", "budget_exhausted", "cancelled"]))
        if mode:
            q = q.where(Run.mode == mode)
        if suite:
            q = q.where(Run.suite == suite)
        runs = [r for r in s.scalars(q) if r.trust in trust]
        groups: dict[tuple, list[Run]] = defaultdict(list)
        for r in runs:
            groups[_group_key(r)].append(r)
        rows = []
        for key, rs in groups.items():
            res = [x for r in rs for x in r.results]
            scored = [x for x in res if x.status != "infra_failure"]
            if not scored:
                continue
            per_run = []
            for r in rs:
                v = [x.overall or 0.0 for x in r.results if x.status != "infra_failure"]
                if v:
                    per_run.append(statistics.fmean(v))
            by_cat, by_diff = defaultdict(list), defaultdict(list)
            for x in scored:
                by_cat[x.category].append(x.overall or 0.0)
                by_diff[str(x.difficulty)].append(x.overall or 0.0)
            metric_means = {m: _mean((x.metrics or {}).get(m) for x in scored if x.status == "ok") for m in METRICS}
            vis = [statistics.fmean([v for v in ((x.metrics or {}).get("ssim"), (x.metrics or {}).get("lpips")) if v is not None])
                   for x in scored if x.status == "ok" and ((x.metrics or {}).get("ssim") is not None)]
            costs = [x.cost_usd for x in scored if x.cost_usd is not None]
            trusts = {r.trust for r in rs}
            latest = max(rs, key=lambda r: r.created_at)
            rows.append({
                "model_key": key[0], "model_version": key[1] or None, "provider": latest.provider, "model": latest.model,
                "mode": key[2], "suite": key[3], "challenge_set_hash": key[4], "benchmark_version": key[5],
                "prompt_version": key[6], "scoring_version": key[7],
                "overall": round(statistics.fmean(x.overall or 0.0 for x in scored), 2),
                "score_std": round(statistics.stdev(per_run), 2) if len(per_run) > 1 else None,
                "category_scores": {k: round(statistics.fmean(v), 2) for k, v in sorted(by_cat.items())},
                "difficulty_scores": {k: round(statistics.fmean(v), 2) for k, v in sorted(by_diff.items())},
                "metrics": metric_means,
                "visual_similarity": round(statistics.fmean(vis), 2) if vis else None,
                "avg_latency_s": _mean(x.latency_s for x in scored),
                "avg_tokens": _mean(((x.input_tokens or 0) + (x.output_tokens or 0)) if x.input_tokens is not None else None for x in scored),
                "avg_cost_usd": round(statistics.fmean(costs), 5) if costs else None,
                "completion_rate": round(sum(1 for x in scored if x.status == "ok") / len(scored), 4),
                "rejected": sum(1 for x in scored if x.status == "rejected"),
                "infra_failures": sum(1 for x in res if x.status == "infra_failure"),
                "n_challenges": len({x.challenge_id for x in scored}),
                "n_results": len(scored),
                "n_runs": len(rs),
                "run_ids": [r.id for r in rs],
                "trust": "verified" if trusts == {"verified"} else ("mock" if "mock" in trusts else "community"),
                "evaluated_at": latest.created_at.isoformat() + "Z",
            })
        rows.sort(key=lambda r: -r["overall"])
        for i, r in enumerate(rows, 1):
            r["rank"] = i
        return rows


def model_profile(model_key: str, trust: Iterable[str] = ("verified", "community", "mock")) -> dict[str, Any]:
    rows = [r for r in leaderboard(trust=trust) if r["model_key"] == model_key]
    with session() as s:
        runs = list(s.scalars(select(Run).where(Run.model_key == model_key).order_by(Run.created_at.desc())))
        history = [run_dict(r, with_results=True) for r in runs[:50]]
    for h in history:
        h.pop("results", None)
    best = max(rows, key=lambda r: r["n_results"], default=None)
    strengths, weaknesses = [], []
    if best:
        cats = sorted(best["category_scores"].items(), key=lambda kv: -kv[1])
        strengths = [c for c, _ in cats[:2]]
        weaknesses = [c for c, _ in cats[-2:][::-1]] if len(cats) > 2 else []
    return {"model_key": model_key, "groups": rows, "history": history, "strengths": strengths, "weaknesses": weaknesses}


def compare_challenge(challenge_id: str, trust: Iterable[str] = ("verified", "community", "mock")) -> list[dict[str, Any]]:
    """Latest scored result per model for one challenge (for the multi-model arena)."""
    trust = set(trust)
    with session() as s:
        q = select(Result, Run).join(Run).where(Result.challenge_id == challenge_id).order_by(Result.created_at.desc())
        seen, out = set(), []
        for x, r in s.execute(q):
            if r.trust not in trust or x.status == "infra_failure":
                continue
            k = (r.model_key, r.mode)
            if k in seen:
                continue
            seen.add(k)
            d = result_dict(x, brief=True)
            d.update(model_key=r.model_key, mode=r.mode, trust=r.trust, is_mock=r.is_mock)
            out.append(d)
        return out


def run_logs(run_id: str, after: int = 0, limit: int = 500) -> list[dict[str, Any]]:
    with session() as s:
        q = select(RunLog).where(RunLog.run_id == run_id, RunLog.id > after).order_by(RunLog.id).limit(limit)
        return [{"id": l.id, "ts": l.ts.isoformat() + "Z", "level": l.level, "message": l.message} for l in s.scalars(q)]


def export_rows(trust: Iterable[str] = ("verified",)) -> list[dict[str, Any]]:
    trust = set(trust)
    out = []
    with session() as s:
        for x, r in s.execute(select(Result, Run).join(Run).order_by(Run.created_at, Result.challenge_id)):
            if r.trust not in trust:
                continue
            row = {"run_id": r.id, "model_key": r.model_key, "model_version": r.model_version, "mode": r.mode,
                   "suite": r.suite, "trust": r.trust, "benchmark_version": r.benchmark_version,
                   "prompt_version": r.prompt_version, "scoring_version": r.scoring_version,
                   "challenge_id": x.challenge_id, "category": x.category, "difficulty": x.difficulty,
                   "repeat": x.repeat_idx, "status": x.status, "overall": x.overall,
                   "input_tokens": x.input_tokens, "output_tokens": x.output_tokens, "cost_usd": x.cost_usd,
                   "latency_s": x.latency_s, "flags": ";".join(f["code"] for f in (x.flags or [])),
                   "evaluated_at": r.created_at.isoformat() + "Z"}
            for m in METRICS:
                row[m] = (x.metrics or {}).get(m)
            out.append(row)
    return out


def to_csv(rows: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return buf.getvalue()


def stats() -> dict[str, Any]:
    with session() as s:
        runs = list(s.scalars(select(Run)))
        n_results = sum(len(r.results) for r in runs)
        return {
            "runs": len(runs),
            "verified_runs": sum(1 for r in runs if r.trust == "verified"),
            "models": len({r.model_key for r in runs if not r.is_mock}),
            "results": n_results,
        }
