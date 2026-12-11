"""DOM-based metrics: text content, text positioning and typography.

Reference and candidate pages are both rendered by the harness, and the text
boxes/computed styles are extracted the same way, so neither side depends on
the other's markup structure. Text elements are matched by content similarity.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from difflib import SequenceMatcher

import numpy as np
from skimage.color import deltaE_ciede2000, rgb2lab

_TOKEN = re.compile(r"[\w$€£%]+(?:[.,:'][\w]+)*", re.U)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def tokens(texts: list[str]) -> Counter:
    c: Counter = Counter()
    for t in texts:
        c.update(_TOKEN.findall(_norm(t)))
    return c


def text_content(ref_texts: list[str], cand_texts: list[str]) -> dict:
    r, c = tokens(ref_texts), tokens(cand_texts)
    if not r:
        return {"score": 100.0 if not c else 50.0, "precision": None, "recall": None}
    inter = sum((r & c).values())
    prec = inter / max(1, sum(c.values()))
    rec = inter / sum(r.values())
    f1 = 0.0 if prec + rec == 0 else 2 * prec * rec / (prec + rec)
    return {"score": 100.0 * f1, "precision": round(prec, 3), "recall": round(rec, 3)}


def _importance(e: dict) -> float:
    return math.sqrt(max(1.0, (e["x1"] - e["x0"]) * (e["y1"] - e["y0"])))


def match(ref: list[dict], cand: list[dict], threshold: float = 0.6) -> list[tuple[int, int | None, float]]:
    """Greedy one-to-one matching by text similarity (largest reference text first)."""
    cn = [_norm(c["text"]) for c in cand]
    used: set[int] = set()
    out = []

    def center(e):
        return ((e["x0"] + e["x1"]) / 2, (e["y0"] + e["y1"]) / 2)

    for i in sorted(range(len(ref)), key=lambda i: -_importance(ref[i])):
        rt = _norm(ref[i]["text"])
        rc = center(ref[i])
        best, bj, bkey = 0.0, None, None
        for j, ct in enumerate(cn):
            if j in used:
                continue
            if ct == rt:
                v = 1.0
            else:
                sm = SequenceMatcher(None, rt, ct, autojunk=False)
                if sm.real_quick_ratio() < threshold or sm.quick_ratio() < threshold:
                    continue
                v = sm.ratio()
            # Ties (e.g. repeated labels) are broken by spatial proximity.
            cc = center(cand[j])
            key = (round(v, 3), -math.hypot(cc[0] - rc[0], cc[1] - rc[1]))
            if bkey is None or key > bkey:
                best, bj, bkey = v, j, key
        if bj is not None and best >= threshold:
            used.add(bj)
            out.append((i, bj, best))
        else:
            out.append((i, None, 0.0))
    return out


_RGB = re.compile(r"rgba?\(([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)")


def _rgb(s: str) -> np.ndarray | None:
    m = _RGB.search(s or "")
    return np.array([float(m.group(i)) for i in (1, 2, 3)]) / 255.0 if m else None


def _family_class(f: str) -> str:
    f = (f or "").lower()
    if any(k in f for k in ("mono", "courier", "consolas", "menlo")):
        return "mono"
    if any(k in f for k in ("georgia", "times", "garamond", "serif")) and "sans-serif" not in f.split(",")[0]:
        first = f.split(",")[0]
        if "sans" not in first:
            return "serif"
    if any(k in f for k in ("impact", "arial black")):
        return "display"
    return "sans"


def _first_family(f: str) -> str:
    return (f or "").split(",")[0].strip().strip("'\"").lower()


def _lh(e: dict) -> float | None:
    v = e.get("line_height") or "normal"
    if v.endswith("px"):
        try:
            return float(v[:-2])
        except ValueError:
            return None
    return None


def _log_ratio_score(a: float, b: float, k: float) -> float:
    if a <= 0 or b <= 0:
        return 0.0
    return math.exp(-k * abs(math.log(a / b)))


def typography_pair(r: dict, c: dict) -> dict:
    fs = _log_ratio_score(c["font_size"], r["font_size"], 2.5)
    fw = 1.0 - min(1.0, abs(c["font_weight"] - r["font_weight"]) / 400)
    fam = (0.7 if _family_class(c["font_family"]) == _family_class(r["font_family"]) else 0.0) + \
          (0.3 if _first_family(c["font_family"]) == _first_family(r["font_family"]) else 0.0)
    rc, cc = _rgb(r["color"]), _rgb(c["color"])
    if rc is not None and cc is not None:
        de = float(deltaE_ciede2000(rgb2lab(rc[None, None, :]), rgb2lab(cc[None, None, :]))[0, 0])
        col = math.exp(-de / 15)
    else:
        col = 0.5
    lr, lc = _lh(r), _lh(c)
    lh = _log_ratio_score(lc, lr, 2.0) if lr and lc else (1.0 if lr is None and lc is None else 0.6)
    return {"score": 0.35 * fs + 0.2 * fw + 0.2 * fam + 0.15 * col + 0.1 * lh,
            "size": fs, "weight": fw, "family": fam, "color": col, "line_height": lh}


def position_pair(r: dict, c: dict, page_w: float) -> float:
    rcx, rcy = (r["x0"] + r["x1"]) / 2, (r["y0"] + r["y1"]) / 2
    ccx, ccy = (c["x0"] + c["x1"]) / 2, (c["y0"] + c["y1"]) / 2
    dist = math.hypot(rcx - ccx, rcy - ccy)
    s_pos = math.exp(-dist / (0.05 * page_w))
    rw, rh = max(1, r["x1"] - r["x0"]), max(1, r["y1"] - r["y0"])
    cw, ch = max(1, c["x1"] - c["x0"]), max(1, c["y1"] - c["y0"])
    s_size = math.exp(-(abs(math.log(cw / rw)) + abs(math.log(ch / rh))))
    return 0.7 * s_pos + 0.3 * s_size


def dom_scores(ref: list[dict], cand: list[dict], page_w: float) -> dict:
    content = text_content([e["text"] for e in ref], [e["text"] for e in cand])
    if not ref:
        return {"text_content": content, "text_position": None, "typography": None, "matched": 0, "ref_texts": 0, "mismatches": []}
    pairs = match(ref, cand)
    tw = pos = typo = 0.0
    mismatches = []
    for i, j, sim in pairs:
        w = _importance(ref[i])
        tw += w
        if j is None:
            if len(mismatches) < 40:
                mismatches.append({"kind": "missing_text", "text": ref[i]["text"][:80], "ref_box": [ref[i][k] for k in ("x0", "y0", "x1", "y1")]})
            continue
        p = position_pair(ref[i], cand[j], page_w)
        t = typography_pair(ref[i], cand[j])
        pos += w * p * sim
        typo += w * t["score"] * sim
        if (t["score"] < 0.7 or p < 0.5) and len(mismatches) < 40:
            mismatches.append({
                "kind": "typography" if t["score"] < 0.7 else "position",
                "text": ref[i]["text"][:80],
                "ref_box": [ref[i][k] for k in ("x0", "y0", "x1", "y1")],
                "cand_box": [cand[j][k] for k in ("x0", "y0", "x1", "y1")],
                "ref_style": {k: ref[i][k] for k in ("font_size", "font_weight", "font_family", "color")},
                "cand_style": {k: cand[j][k] for k in ("font_size", "font_weight", "font_family", "color")},
            })
    matched = sum(1 for _, j, _ in pairs if j is not None)
    return {
        "text_content": content,
        "text_position": 100.0 * pos / tw,
        "typography": 100.0 * typo / tw,
        "matched": matched,
        "ref_texts": len(ref),
        "cand_texts": len(cand),
        "mismatches": mismatches,
    }
