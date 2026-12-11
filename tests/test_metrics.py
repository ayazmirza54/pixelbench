"""Scoring-engine validation: identical, distorted and progressively degraded images."""

import json

import cv2
import numpy as np
import pytest

from pixelbench.evaluation import WEIGHTS_V1, challenge_score, combine
from pixelbench.evaluation import dom_metrics as D
from pixelbench.evaluation import image_metrics as M

from .conftest import has_lpips


@pytest.fixture(scope="module")
def ref(public_dir):
    return M.load_rgb(public_dir / "PB-005" / "reference-desktop.png")


@pytest.fixture(scope="module")
def ref_dom(public_dir):
    return json.loads((public_dir / "PB-005" / "dom-desktop.json").read_text())


def shift(img, dx):
    out = np.empty_like(img)
    out[:] = img[0, 0]
    out[:, dx:] = img[:, : img.shape[1] - dx]
    return out


def blur(img, s):
    return cv2.GaussianBlur(img, (0, 0), s)


def recolor(img, k):
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV).astype(np.int16)
    hsv[..., 0] = (hsv[..., 0] + k) % 180
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)


def test_identical_scores_maximum(ref):
    p = M.prepare(ref, ref.copy())
    assert M.ssim(p)[0] == pytest.approx(100, abs=1e-3)
    assert M.pixel_diff(p)[0] == pytest.approx(100)
    assert M.color(p)["score"] == pytest.approx(100)
    assert M.edges(p) == pytest.approx(100)
    assert M.components(p)["score"] == pytest.approx(100)
    if has_lpips():
        assert M.lpips_score(p)[0] == pytest.approx(100, abs=0.01)


@pytest.mark.parametrize("op,levels", [(blur, [1, 2, 4, 8]), (shift, [2, 8, 24, 64]), (recolor, [5, 20, 45, 90])])
def test_progressive_degradation_is_monotonic(ref, op, levels):
    ssims, colors, lp = [], [], []
    for lv in levels:
        p = M.prepare(ref, op(ref, lv))
        ssims.append(M.ssim(p)[0])
        colors.append(M.color(p)["score"])
        if has_lpips():
            lp.append(M.lpips_score(p)[0])
    if op is not recolor:  # hue rotation barely changes luminance structure
        assert all(a >= b - 0.5 for a, b in zip(ssims, ssims[1:])), ssims
        assert ssims[0] > ssims[-1] + 5
    if op is not shift:
        assert all(a >= b - 0.5 for a, b in zip(colors, colors[1:])), colors
    if lp and op is not recolor:
        assert all(a >= b - 1.0 for a, b in zip(lp, lp[1:])), lp


def test_blank_page_scores_low(ref):
    blank = np.full_like(ref, 255)
    p = M.prepare(ref, blank)
    assert M.ssim(p)[0] < 65
    assert M.edges(p) == 0
    assert M.components(p)["score"] < 20
    assert M.color(p)["score"] < 70
    if has_lpips():
        assert M.lpips_score(p)[0] < 30


def test_empty_background_does_not_inflate(ref):
    """A small widget on a huge empty canvas: a blank candidate must not look ~identical."""
    canvas = np.full((900, 1440, 3), 250, np.uint8)
    canvas[400:470, 600:840] = (40, 40, 200)
    cv2.putText(canvas, "Pricing", (620, 445), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
    blank = np.full_like(canvas, 250)
    p = M.prepare(canvas, blank)
    naive = float(np.mean(1 - np.abs(canvas.astype(int) - blank.astype(int)).mean(axis=2) / 255)) * 100
    assert naive > 97  # an unweighted pixel metric would call this nearly identical
    assert M.pixel_diff(p)[0] < naive
    assert M.ssim(p)[0] < 70


def test_heatmap_written(ref, tmp_path):
    out = tmp_path / "h.png"
    M.heatmap(ref, shift(ref, 10), out)
    assert out.exists() and out.stat().st_size > 1000


def test_dom_identical_and_missing(ref_dom):
    texts = ref_dom["texts"]
    same = D.dom_scores(texts, texts, 1440)
    assert same["typography"] == pytest.approx(100)
    assert same["text_position"] == pytest.approx(100)
    assert same["text_content"]["score"] == pytest.approx(100)
    half = D.dom_scores(texts, texts[: len(texts) // 2], 1440)
    assert half["text_content"]["score"] < 80
    assert half["typography"] < 90


def test_typography_penalises_style_changes(ref_dom):
    texts = ref_dom["texts"]
    bigger = [dict(t, font_size=t["font_size"] * 1.5) for t in texts]
    serif = [dict(t, font_family="'Courier New', monospace") for t in texts]
    s_big = D.dom_scores(texts, bigger, 1440)["typography"]
    s_serif = D.dom_scores(texts, serif, 1440)["typography"]
    assert s_big < 90 and s_serif < 90


def test_duplicate_texts_matched_by_position():
    ref = [{"text": "View", "x0": 0, "y0": 0, "x1": 40, "y1": 20, "font_size": 14, "font_weight": 400, "font_family": "Arial", "line_height": "normal", "color": "rgb(0,0,0)"},
           {"text": "View", "x0": 0, "y0": 500, "x1": 40, "y1": 520, "font_size": 14, "font_weight": 400, "font_family": "Arial", "line_height": "normal", "color": "rgb(0,0,0)"}]
    out = D.dom_scores(ref, list(reversed(ref)), 1440)
    assert out["text_position"] == pytest.approx(100)


def test_weight_renormalisation():
    vals = {"ssim": 80, "lpips": None, "layout": 60, "color": None, "typography": None, "responsive": None, "functional": None}
    score, applied = combine(vals, WEIGHTS_V1)
    assert sum(applied.values()) == pytest.approx(1.0)
    assert score == pytest.approx((80 * 0.25 + 60 * 0.15) / 0.40)


def test_challenge_score_functional_and_responsive():
    prim = {"metrics": {"ssim": 90, "lpips": 90, "layout": 90, "color": 90, "typography": 90}}
    sec = [{"metrics": {"ssim": 50, "lpips": 50, "layout": 50}}]
    s = challenge_score(prim, sec, [{"passed": True}, {"passed": False}])
    assert s["metrics"]["responsive"] == 50 and s["metrics"]["functional"] == 50
    assert s["overall"] < 90
    assert s["applied_weights"].keys() == set(WEIGHTS_V1)
