"""Combine metrics into per-viewport and per-challenge scores.

Weights are an initial *experimental* configuration, not a validated standard.
Metrics that do not apply (or cannot be computed, e.g. LPIPS without torch) are
dropped and the remaining weights are renormalised; the applied weights are
stored with every result.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pixelbench import EVAL_ENGINE_VERSION

from . import dom_metrics as D
from . import image_metrics as M

SCORING_VERSION = "weights-v1"
WEIGHTS_V1: dict[str, float] = {
    "ssim": 0.25,
    "lpips": 0.25,
    "layout": 0.15,
    "color": 0.10,
    "typography": 0.10,
    "responsive": 0.10,
    "functional": 0.05,
}
# Layout accuracy is itself a composite of three independent signals.
LAYOUT_PARTS = {"text_position": 0.4, "components": 0.3, "edges": 0.3}


def combine(values: dict[str, float | None], weights: dict[str, float]) -> tuple[float, dict[str, float]]:
    used = {k: w for k, w in weights.items() if values.get(k) is not None}
    total = sum(used.values())
    if total == 0:
        return 0.0, {}
    norm = {k: w / total for k, w in used.items()}
    return sum(values[k] * w for k, w in norm.items()), {k: round(v, 4) for k, v in norm.items()}


def evaluate_viewport(ref_png: Path, cand_png: Path, ref_dom: dict, cand_texts: list[dict], page_w: float,
                      heatmap_out: Path | None = None) -> dict[str, Any]:
    ref_rgb, cand_rgb = M.load_rgb(ref_png), M.load_rgb(cand_png)
    pair = M.prepare(ref_rgb, cand_rgb)
    ssim, smap = M.ssim(pair)
    lp, lp_dist = M.lpips_score(pair)
    pix, _ = M.pixel_diff(pair)
    col = M.color(pair)
    edge = M.edges(pair)
    comp = M.components(pair)
    region = M.region_scores(smap, pair.weights)
    dom = D.dom_scores(ref_dom["texts"], cand_texts, page_w)
    layout_vals = {"text_position": dom["text_position"], "components": comp["score"], "edges": edge}
    layout, _ = combine(layout_vals, LAYOUT_PARTS)
    if heatmap_out is not None:
        M.heatmap(ref_rgb, cand_rgb, heatmap_out)
    r = lambda v: None if v is None else round(float(v), 2)  # noqa: E731
    return {
        "metrics": {
            "ssim": r(ssim),
            "lpips": r(lp),
            "layout": r(layout),
            "color": r(col["score"]),
            "typography": r(dom["typography"]),
        },
        "details": {
            "lpips_distance": None if lp_dist is None else round(lp_dist, 4),
            "pixel": r(pix),
            "edges": r(edge),
            "components": {k: r(v) if k == "score" else v for k, v in comp.items()},
            "region": region,
            "color": col,
            "text_content": {k: r(v) if k == "score" else v for k, v in dom["text_content"].items()},
            "text_position": r(dom["text_position"]),
            "text_matched": dom["matched"],
            "ref_texts": dom["ref_texts"],
            "cand_texts": dom.get("cand_texts", len(cand_texts)),
            "height_ratio": round(pair.height_ratio, 3),
            "mismatches": dom["mismatches"],
        },
    }


def visual_composite(vp_eval: dict) -> float:
    m = vp_eval["metrics"]
    vals = [v for v in (m["ssim"], m["lpips"], m["layout"]) if v is not None]
    return sum(vals) / len(vals) if vals else 0.0


def challenge_score(primary: dict, secondary: list[dict], functional: list[dict] | None,
                    weights: dict[str, float] = WEIGHTS_V1) -> dict[str, Any]:
    values: dict[str, float | None] = dict(primary["metrics"])
    values["responsive"] = round(sum(visual_composite(s) for s in secondary) / len(secondary), 2) if secondary else None
    values["functional"] = round(100.0 * sum(t["passed"] for t in functional) / len(functional), 2) if functional else None
    overall, applied = combine(values, weights)
    return {
        "overall": round(overall, 2),
        "metrics": values,
        "applied_weights": applied,
        "scoring_version": SCORING_VERSION,
        "engine_version": EVAL_ENGINE_VERSION,
    }
