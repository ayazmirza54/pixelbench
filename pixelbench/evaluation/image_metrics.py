"""Image-space similarity metrics. All functions are deterministic.

Foreground awareness: a pixel is foreground if it differs from the image's
dominant border colour. The union of both images' foreground masks (dilated)
is foreground. Weighted means give foreground a fixed 85% share and background
15%, independent of how much of the page is empty, so a blank or nearly blank
candidate cannot score well on mostly-empty pages.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from skimage.color import deltaE_ciede2000, rgb2lab
from skimage.metrics import structural_similarity

BG_WEIGHT = 0.1
ANALYSIS_WIDTH = 800
FG_THRESHOLD = 18


@dataclass
class Pair:
    ref: np.ndarray  # HxWx3 uint8, analysis scale
    cand: np.ndarray
    weights: np.ndarray  # HxW float32 in [BG_WEIGHT, 1]
    fg_ref: np.ndarray  # bool
    fg_cand: np.ndarray
    scale: float  # analysis px per CSS px
    height_ratio: float  # cand_h / ref_h before padding


def background_color(img: np.ndarray) -> np.ndarray:
    border = np.concatenate([img[0], img[-1], img[:, 0], img[:, -1]]).reshape(-1, 3)
    q = (border // 8).astype(np.int32)
    keys = q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2]
    vals, counts = np.unique(keys, return_counts=True)
    k = vals[counts.argmax()]
    sel = border[keys == k]
    return sel.mean(axis=0)


def foreground(img: np.ndarray) -> np.ndarray:
    bg = background_color(img)
    return (np.abs(img.astype(np.int16) - bg.astype(np.int16)).max(axis=2) > FG_THRESHOLD)


def _pad(img: np.ndarray, h: int) -> np.ndarray:
    if img.shape[0] >= h:
        return img[:h]
    bg = background_color(img).astype(np.uint8)
    pad = np.broadcast_to(bg, (h - img.shape[0], img.shape[1], 3))
    return np.concatenate([img, pad], axis=0)


def load_rgb(path: str | Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"))


def prepare(ref_rgb: np.ndarray, cand_rgb: np.ndarray, analysis_width: int = ANALYSIS_WIDTH) -> Pair:
    if cand_rgb.shape[1] != ref_rgb.shape[1]:
        nh = max(1, round(cand_rgb.shape[0] * ref_rgb.shape[1] / cand_rgb.shape[1]))
        cand_rgb = cv2.resize(cand_rgb, (ref_rgb.shape[1], nh), interpolation=cv2.INTER_AREA)
    height_ratio = cand_rgb.shape[0] / ref_rgb.shape[0]
    h = max(ref_rgb.shape[0], cand_rgb.shape[0])
    ref, cand = _pad(ref_rgb, h), _pad(cand_rgb, h)
    scale = min(1.0, analysis_width / ref.shape[1])
    if scale < 1.0:
        size = (round(ref.shape[1] * scale), round(h * scale))
        ref = cv2.resize(ref, size, interpolation=cv2.INTER_AREA)
        cand = cv2.resize(cand, size, interpolation=cv2.INTER_AREA)
    fr, fc = foreground(ref), foreground(cand)
    union = (fr | fc).astype(np.uint8)
    k = max(3, int(12 * scale) | 1)
    union = cv2.dilate(union, np.ones((k, k), np.uint8))
    weights = BG_WEIGHT + (1 - BG_WEIGHT) * union.astype(np.float32)
    return Pair(ref, cand, weights, fr, fc, scale, height_ratio)


FG_SHARE = 0.85  # foreground contributes 85% of a weighted mean regardless of its area


def _wmean(x: np.ndarray, w: np.ndarray) -> float:
    """Area-independent foreground-weighted mean: FG_SHARE * mean(fg) + (1 - FG_SHARE) * mean(bg)."""
    fg = w > (BG_WEIGHT + 1.0) / 2
    nf = int(fg.sum())
    if 0 < nf < fg.size:
        return float(FG_SHARE * x[fg].mean() + (1 - FG_SHARE) * x[~fg].mean())
    return float(x.mean())


def _gray(a: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)


# ------------------------------------------------------------------ SSIM
def ssim(p: Pair) -> tuple[float, np.ndarray]:
    _, smap = structural_similarity(_gray(p.ref), _gray(p.cand), data_range=255, full=True, gaussian_weights=True, sigma=1.5, use_sample_covariance=False)
    return 100.0 * max(0.0, _wmean(smap, p.weights)), smap


def region_scores(smap: np.ndarray, weights: np.ndarray, cols: int = 4) -> dict:
    """Tile-wise SSIM so local failures are visible even when the global mean is high."""
    h, w = smap.shape
    tile = max(1, w // cols)
    rows = max(1, math.ceil(h / tile))
    grid, tw = [], []
    for r in range(rows):
        row = []
        for c in range(cols):
            sl = (slice(r * tile, min(h, (r + 1) * tile)), slice(c * tile, w if c == cols - 1 else (c + 1) * tile))
            s = 100.0 * max(0.0, _wmean(smap[sl], weights[sl]))
            fgw = float((weights[sl] > BG_WEIGHT + 1e-6).mean())
            row.append(round(s, 1))
            tw.append((s, max(fgw, 0.02)))
        grid.append(row)
    score = sum(s * w for s, w in tw) / sum(w for _, w in tw)
    return {"score": round(score, 2), "grid": grid, "worst": round(min(s for s, _ in tw), 1)}


# ------------------------------------------------------------------ LPIPS
_LPIPS = {"model": None, "error": None}


def lpips_available() -> tuple[bool, str | None]:
    if _LPIPS["model"] is not None:
        return True, None
    if _LPIPS["error"]:
        return False, _LPIPS["error"]
    try:
        import lpips  # noqa: F401
        import torch  # noqa: F401

        import contextlib
        import io

        with contextlib.redirect_stdout(io.StringIO()):
            model = lpips.LPIPS(net="alex", spatial=True, verbose=False)
        model.eval()
        _LPIPS["model"] = model
        return True, None
    except Exception as e:  # noqa: BLE001 - missing torch or weights download blocked
        _LPIPS["error"] = f"{type(e).__name__}: {e}"[:300]
        return False, _LPIPS["error"]


LPIPS_DMAX = 0.7  # distance at/above which similarity is 0 (see docs/methodology.md)


def lpips_score(p: Pair, width: int = 512) -> tuple[float | None, float | None]:
    ok, _ = lpips_available()
    if not ok:
        return None, None
    import torch

    model = _LPIPS["model"]
    s = width / p.ref.shape[1]
    size = (width, max(32, round(p.ref.shape[0] * s)))

    def t(a):
        a = cv2.resize(a, size, interpolation=cv2.INTER_AREA).astype(np.float32) / 127.5 - 1.0
        return torch.from_numpy(a).permute(2, 0, 1).unsqueeze(0)

    with torch.no_grad():
        dmap = model(t(p.ref), t(p.cand)).squeeze().cpu().numpy()
    w = cv2.resize(p.weights, (dmap.shape[1], dmap.shape[0]), interpolation=cv2.INTER_AREA)
    d = _wmean(dmap, w)
    return 100.0 * max(0.0, 1.0 - min(d, LPIPS_DMAX) / LPIPS_DMAX), d


# ------------------------------------------------------------------ pixel / heatmap
def pixel_diff(p: Pair) -> tuple[float, np.ndarray]:
    diff = np.abs(p.ref.astype(np.int16) - p.cand.astype(np.int16)).mean(axis=2).astype(np.float32)
    return 100.0 * (1.0 - _wmean(diff, p.weights) / 255.0), diff


def heatmap(ref_full: np.ndarray, cand_full: np.ndarray, out: Path) -> None:
    """Full-resolution difference heatmap blended over the dimmed reference."""
    h = max(ref_full.shape[0], cand_full.shape[0])
    if cand_full.shape[1] != ref_full.shape[1]:
        nh = round(cand_full.shape[0] * ref_full.shape[1] / cand_full.shape[1])
        cand_full = cv2.resize(cand_full, (ref_full.shape[1], nh))
        h = max(ref_full.shape[0], nh)
    r, c = _pad(ref_full, h), _pad(cand_full, h)
    diff = np.abs(r.astype(np.int16) - c.astype(np.int16)).max(axis=2).astype(np.float32)
    diff = cv2.GaussianBlur(diff, (0, 0), 1.2)
    norm = np.clip(diff * 2.0, 0, 255).astype(np.uint8)
    colored = cv2.cvtColor(cv2.applyColorMap(norm, cv2.COLORMAP_INFERNO), cv2.COLOR_BGR2RGB)
    base = np.repeat(_gray(r)[..., None], 3, axis=2).astype(np.float32) * 0.35
    alpha = (norm.astype(np.float32) / 255.0)[..., None] ** 0.6
    out_img = (base * (1 - alpha) + colored.astype(np.float32) * alpha).clip(0, 255).astype(np.uint8)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out_img).save(out, optimize=True)


# ------------------------------------------------------------------ colour
DE_SCALE = 10.0  # score = 100 * exp(-dE / DE_SCALE)


def _de_score(de: float) -> float:
    return 100.0 * math.exp(-de / DE_SCALE)


def _palette(lab: np.ndarray, k: int = 8) -> tuple[np.ndarray, np.ndarray]:
    """Deterministic dominant colours: top-k Lab histogram bins (bin means + shares)."""
    px = lab.reshape(-1, 3).astype(np.float64)
    q = np.stack([np.clip(px[:, 0] // 12.5, 0, 7), np.clip((px[:, 1] + 128) // 32, 0, 7), np.clip((px[:, 2] + 128) // 32, 0, 7)], 1).astype(np.int64)
    keys = q[:, 0] * 64 + q[:, 1] * 8 + q[:, 2]
    vals, inv, counts = np.unique(keys, return_inverse=True, return_counts=True)
    order = np.argsort(-counts, kind="stable")[:k]
    centers = np.stack([px[inv == o].mean(axis=0) for o in order])
    share = counts[order].astype(np.float64)
    return centers, share / share.sum()


def _palette_distance(a: tuple, b: tuple) -> float:
    def one(x, y):
        cx, wx = x
        cy, _ = y
        d = [float(deltaE_ciede2000(c[None, None, :], cy[:, None, :]).min()) for c in cx]
        return float(np.dot(d, wx))
    return 0.5 * (one(a, b) + one(b, a))


def color(p: Pair) -> dict:
    s = 360 / p.ref.shape[1]
    size = (360, max(8, round(p.ref.shape[0] * s)))
    r = cv2.GaussianBlur(cv2.resize(p.ref, size, interpolation=cv2.INTER_AREA), (0, 0), 1.0)
    c = cv2.GaussianBlur(cv2.resize(p.cand, size, interpolation=cv2.INTER_AREA), (0, 0), 1.0)
    lr, lc = rgb2lab(r), rgb2lab(c)
    # Colour is judged almost entirely on foreground: matching an empty background is easy.
    w = np.where(cv2.resize(p.weights, size, interpolation=cv2.INTER_AREA) > BG_WEIGHT + 0.05, 1.0, 0.02).astype(np.float32)
    local = _wmean(deltaE_ciede2000(lr, lc), w)
    pal = _palette_distance(_palette(lr), _palette(lc))
    score = 0.6 * _de_score(local) + 0.4 * _de_score(pal)
    return {"score": score, "mean_delta_e": round(local, 2), "palette_delta_e": round(pal, 2)}


# ------------------------------------------------------------------ edges / components
def edges(p: Pair) -> float:
    er = cv2.Canny(_gray(p.ref), 60, 160) > 0
    ec = cv2.Canny(_gray(p.cand), 60, 160) > 0
    if er.sum() == 0 and ec.sum() == 0:
        return 100.0
    if er.sum() == 0 or ec.sum() == 0:
        return 0.0
    k = np.ones((5, 5), np.uint8)
    dr = cv2.dilate(er.astype(np.uint8), k) > 0
    dc = cv2.dilate(ec.astype(np.uint8), k) > 0
    prec = (ec & dr).sum() / ec.sum()
    rec = (er & dc).sum() / er.sum()
    return 0.0 if prec + rec == 0 else 100.0 * 2 * prec * rec / (prec + rec)


def _blocks(fg: np.ndarray) -> list[tuple[int, int, int, int]]:
    k = max(3, int(fg.shape[1] / 90) | 1)
    closed = cv2.morphologyEx(fg.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(closed, connectivity=8)
    min_area = fg.size * 0.0008
    out = []
    for i in range(1, n):
        x, y, w, h, a = stats[i]
        if a >= min_area and w * h < fg.size * 0.9:
            out.append((x, y, x + w, y + h))
    return out


def _iou(a, b) -> float:
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / u if u else 0.0


def components(p: Pair) -> dict:
    br, bc = _blocks(p.fg_ref), _blocks(p.fg_cand)
    if not br:
        return {"score": 100.0 if not bc else 50.0, "ref_blocks": 0, "cand_blocks": len(bc)}
    used, tot, acc = set(), 0.0, 0.0
    for b in sorted(br, key=lambda b: -(b[2] - b[0]) * (b[3] - b[1])):
        area = (b[2] - b[0]) * (b[3] - b[1])
        best, bi = 0.0, None
        for j, c in enumerate(bc):
            if j in used:
                continue
            v = _iou(b, c)
            if v > best:
                best, bi = v, j
        if bi is not None and best > 0.1:
            used.add(bi)
        else:
            best = 0.0
        tot += area
        acc += area * best
    # Penalise large spurious candidate blocks.
    extra = sum((c[2] - c[0]) * (c[3] - c[1]) for j, c in enumerate(bc) if j not in used)
    total_ref = sum((b[2] - b[0]) * (b[3] - b[1]) for b in br)
    penalty = min(0.3, 0.3 * extra / max(total_ref, 1))
    return {"score": max(0.0, 100.0 * (acc / tot) * (1 - penalty)), "ref_blocks": len(br), "cand_blocks": len(bc)}
