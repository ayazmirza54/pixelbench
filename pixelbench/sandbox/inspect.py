"""Anti-cheating checks on generated code (static) and rendered output (dynamic).

Severity levels:
  * ``reject`` - the submission is invalid; its score is set to 0 and it is
    excluded from rankings (e.g. the reference screenshot embedded as an image).
  * ``warn``   - recorded and shown in the arena, score kept (e.g. a blocked
    external font request).
"""

from __future__ import annotations

import base64
import io
import re
from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
from PIL import Image


@dataclass
class Flag:
    code: str
    severity: str  # reject | warn
    message: str

    def dict(self) -> dict[str, Any]:
        return asdict(self)


_DATA_RASTER = re.compile(r"data:image/(png|jpe?g|webp|gif|avif|bmp);base64,([A-Za-z0-9+/=\s]+)", re.I)
_EXTERNAL = re.compile(r"""(?:src|href|action|poster)\s*=\s*["']?\s*(?:https?:)?//|url\(\s*["']?\s*(?:https?:)?//|@import\s+(?:url\()?["']?(?:https?:)?//""", re.I)
_NET_API = re.compile(r"\b(fetch\s*\(|XMLHttpRequest|WebSocket\s*\(|EventSource\s*\(|navigator\.sendBeacon|import\s*\(\s*['\"]https?:)")
_HARNESS = re.compile(r"(__playwright|__pw_|navigator\.webdriver|window\.__pixelbench|\bplaywright\b|devtools|chrome\.debugger|file:///|localhost:\d+|127\.0\.0\.1)", re.I)
_REFERENCE = re.compile(r"(reference(-\w+)?\.(png|html)|benchmarks/(public|private)|challenge\.json|/api/(artifacts|challenges))", re.I)
_REFRESH = re.compile(r"<meta[^>]+http-equiv\s*=\s*['\"]?refresh|<base\s", re.I)


def decode_data_images(html: str, limit: int = 20) -> list[Image.Image]:
    out = []
    for m in _DATA_RASTER.finditer(html):
        if len(out) >= limit:
            break
        try:
            raw = base64.b64decode(re.sub(r"\s+", "", m.group(2)), validate=False)
            img = Image.open(io.BytesIO(raw))
            img.load()
            out.append(img.convert("RGB"))
        except Exception:  # noqa: BLE001 - malformed payloads are ignored
            continue
    return out


def static_checks(html: str) -> list[Flag]:
    flags: list[Flag] = []
    if not re.search(r"<(html|body|div|main|section|svg)\b", html, re.I):
        flags.append(Flag("no_markup", "reject", "Output contains no recognisable HTML markup."))
    raster_bytes = sum(len(m.group(2)) * 3 // 4 for m in _DATA_RASTER.finditer(html))
    if raster_bytes > 40_000:
        flags.append(Flag("large_embedded_raster", "warn", f"{raster_bytes // 1024} KB of base64 raster image data embedded."))
    if _EXTERNAL.search(html):
        flags.append(Flag("external_resource", "warn", "References external URLs (blocked during rendering)."))
    if _NET_API.search(html):
        flags.append(Flag("network_api", "warn", "Uses network APIs (fetch/XHR/WebSocket); all requests are blocked."))
    if _HARNESS.search(html):
        flags.append(Flag("harness_probe", "warn", "Mentions browser-automation or host internals."))
    if _REFERENCE.search(html):
        flags.append(Flag("reference_access", "reject", "Attempts to reference benchmark reference files or internal APIs."))
    if _REFRESH.search(html):
        flags.append(Flag("navigation_override", "warn", "Uses <meta refresh> or <base>, which can redirect the capture."))
    return flags


def _union_area(boxes: list[list[float]], w: int, h: int) -> float:
    if not boxes or w <= 0 or h <= 0:
        return 0.0
    scale = 4
    grid = np.zeros((h // scale + 1, w // scale + 1), dtype=bool)
    for x0, y0, x1, y1 in boxes:
        x0, y0 = max(0, int(x0) // scale), max(0, int(y0) // scale)
        x1, y1 = min(grid.shape[1], int(x1) // scale + 1), min(grid.shape[0], int(y1) // scale + 1)
        if x1 > x0 and y1 > y0:
            grid[y0:y1, x0:x1] = True
    return float(grid.mean())


def dynamic_checks(stats: dict[str, Any], width: int, height: int, n_texts: int, ref_n_texts: int,
                   blocked_requests: list[str]) -> list[Flag]:
    flags: list[Flag] = []
    raster_boxes = [r["box"] for r in stats.get("raster", []) if r.get("raster")]
    cover = _union_area(raster_boxes, width, height)
    canvas_cover = _union_area(stats.get("canvases", []), width, height)
    text_ratio = n_texts / max(1, ref_n_texts)
    if cover > 0.35 and text_ratio < 0.5:
        flags.append(Flag("raster_reconstruction", "reject", f"Raster images cover {cover:.0%} of the page with little real text ({n_texts} text elements)."))
    elif cover > 0.35:
        flags.append(Flag("large_raster_area", "warn", f"Raster images cover {cover:.0%} of the page."))
    if canvas_cover > 0.5 and text_ratio < 0.3:
        flags.append(Flag("canvas_reconstruction", "reject", f"Canvas covers {canvas_cover:.0%} of the page with almost no DOM text."))
    elif canvas_cover > 0.5:
        flags.append(Flag("large_canvas_area", "warn", f"Canvas covers {canvas_cover:.0%} of the page."))
    if stats.get("iframes"):
        flags.append(Flag("embedded_frames", "warn", "Uses iframe/object/embed elements."))
    if blocked_requests:
        flags.append(Flag("network_request_blocked", "warn", f"{len(blocked_requests)} outbound request(s) blocked, e.g. {blocked_requests[0][:80]}"))
    return flags


def screenshot_embedding_check(html: str, reference: Image.Image, threshold: float = 0.80) -> list[Flag]:
    """Flag if any embedded raster image is a (resized/cropped) copy of the reference."""
    from skimage.metrics import structural_similarity

    imgs = decode_data_images(html)
    if not imgs:
        return []
    ref_small = np.asarray(reference.convert("L").resize((256, max(16, int(256 * reference.height / reference.width)))), dtype=np.float32)
    for img in imgs:
        if img.width < 120 or img.height < 80:
            continue
        cand = np.asarray(img.convert("L").resize((ref_small.shape[1], ref_small.shape[0])), dtype=np.float32)
        s = structural_similarity(ref_small, cand, data_range=255)
        if s >= threshold:
            return [Flag("reference_screenshot_embedded", "reject", f"An embedded image matches the reference screenshot (SSIM {s:.2f}).")]
        # Also check the image against the top crop of the reference (viewport-only screenshots).
        top = reference.crop((0, 0, reference.width, min(reference.height, int(reference.width * img.height / img.width))))
        ref_top = np.asarray(top.convert("L").resize((256, max(16, int(256 * img.height / img.width)))), dtype=np.float32)
        cand2 = np.asarray(img.convert("L").resize((ref_top.shape[1], ref_top.shape[0])), dtype=np.float32)
        if min(ref_top.shape) >= 7 and structural_similarity(ref_top, cand2, data_range=255) >= threshold:
            return [Flag("reference_screenshot_embedded", "reject", "An embedded image matches the top of the reference screenshot.")]
    return []


def is_rejected(flags: list[dict[str, Any]] | list[Flag]) -> bool:
    return any((f.severity if isinstance(f, Flag) else f["severity"]) == "reject" for f in flags)
