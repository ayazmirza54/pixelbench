"""Isolated, deterministic rendering of untrusted HTML with Playwright/Chromium.

Isolation layers (local mode):
  * a fresh browser context per render (no shared storage, cookies or cache);
  * the page is loaded with ``set_content`` on ``about:blank`` - no file:// or
    http origin, so the page cannot read the filesystem or the API;
  * every network request except ``data:``/``blob:``/``about:`` is aborted and
    recorded (used by anti-cheat);
  * service workers, downloads and permissions are blocked;
  * hard time limits; a hung page is torn down with its context.
  * Chromium's OS sandbox is enabled unless PIXELBENCH_CHROMIUM_SANDBOX=0.
In Docker the process additionally runs as a non-root user on a read-only
filesystem with all capabilities dropped and memory/CPU/PID limits
(see docker-compose.yml). Outbound requests from rendered pages are blocked by
interception; the container itself needs egress to reach model APIs.

Determinism: fixed viewport/DPR, locale en-US, timezone UTC, reduced motion,
frozen clock, seeded Math.random, animations/transitions disabled and fonts
awaited before capture.
"""

from __future__ import annotations

import asyncio
import os
import platform
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pixelbench.schemas import TestStep, Viewport

MAX_HTML_BYTES = 2_000_000
MAX_CAPTURE_HEIGHT = 4000
FIXED_TIME_ISO = "2025-01-01T12:00:00Z"

CHROMIUM_ARGS = [
    "--disable-gpu",
    "--font-render-hinting=none",
    "--disable-lcd-text",
    "--force-color-profile=srgb",
    "--hide-scrollbars",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-sync",
    "--no-first-run",
    "--mute-audio",
]

INIT_SCRIPT = """
(() => {
  let s = 0x9e3779b9 >>> 0;
  Math.random = function () { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
})();
"""

FREEZE_CSS = (
    "*,*::before,*::after{animation-duration:0s!important;animation-delay:0s!important;"
    "animation-iteration-count:1!important;transition:none!important;caret-color:transparent!important}"
)

EXTRACT_JS = r"""
() => {
  const texts = []; const byEl = new Map();
  const skip = new Set(['SCRIPT','STYLE','NOSCRIPT','TITLE','TEMPLATE']);
  const w = document.createTreeWalker(document.body || document.documentElement, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) {
    const n = w.currentNode; const txt = (n.textContent || '').replace(/\s+/g, ' ').trim();
    if (!txt) continue; const el = n.parentElement; if (!el || skip.has(el.tagName)) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || parseFloat(cs.opacity) === 0) continue;
    const r = document.createRange(); r.selectNodeContents(n); const b = r.getBoundingClientRect();
    if (b.width < 1 || b.height < 1) continue;
    let e = byEl.get(el);
    if (!e) {
      e = {text: '', x0: b.left, y0: b.top + scrollY, x1: b.right, y1: b.bottom + scrollY,
           font_size: parseFloat(cs.fontSize) || 0, font_weight: parseInt(cs.fontWeight) || 400,
           font_family: cs.fontFamily, line_height: cs.lineHeight, color: cs.color,
           text_transform: cs.textTransform, font_style: cs.fontStyle};
      byEl.set(el, e); texts.push(e);
    }
    e.text += (e.text ? ' ' : '') + txt;
    e.x0 = Math.min(e.x0, b.left); e.y0 = Math.min(e.y0, b.top + scrollY);
    e.x1 = Math.max(e.x1, b.right); e.y1 = Math.max(e.y1, b.bottom + scrollY);
  }
  const area = (r) => Math.max(0, r.width) * Math.max(0, r.height);
  const box = (r) => [r.left, r.top + scrollY, r.right, r.bottom + scrollY];
  const raster = []; const canvases = []; let bgImages = 0;
  const isRaster = (u) => /^data:image\/(png|jpe?g|webp|gif|avif|bmp)/i.test(u) || /^(https?:|blob:|file:)/i.test(u) || /\.(png|jpe?g|webp|gif|avif|bmp)(\?|$)/i.test(u);
  for (const img of document.images) { const r = img.getBoundingClientRect(); if (area(r) > 0) raster.push({kind:'img', box: box(r), src: (img.currentSrc||img.src||'').slice(0,64), raster: isRaster(img.currentSrc||img.src||'')}); }
  for (const im of document.querySelectorAll('image')) { const r = im.getBoundingClientRect(); const h = im.getAttribute('href') || im.getAttribute('xlink:href') || ''; if (area(r) > 0) raster.push({kind:'svg-image', box: box(r), src: h.slice(0,64), raster: isRaster(h)}); }
  for (const el of document.querySelectorAll('*')) {
    const cs = getComputedStyle(el); const bi = cs.backgroundImage || '';
    if (bi.includes('url(')) { bgImages++; const m = bi.match(/url\(["']?([^"')]*)/); const u = m ? m[1] : '';
      const r = el.getBoundingClientRect(); if (area(r) > 0) raster.push({kind:'background', box: box(r), src: u.slice(0,64), raster: isRaster(u)}); }
  }
  for (const c of document.querySelectorAll('canvas')) { const r = c.getBoundingClientRect(); if (area(r) > 0) canvases.push(box(r)); }
  const de = document.documentElement;
  return {texts, stats: {
    raster, canvases, background_images: bgImages,
    elements: document.querySelectorAll('*').length,
    svgs: document.querySelectorAll('svg').length,
    iframes: document.querySelectorAll('iframe,object,embed,frame').length,
    scroll_width: de.scrollWidth, scroll_height: de.scrollHeight,
    text_chars: (document.body ? document.body.innerText : '').length,
  }};
}
"""

VISIBLE_TEXT_JS = r"""
(needle) => {
  const want = needle.replace(/\s+/g, ' ').trim().toLowerCase(); let count = 0;
  const esc = want.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const re = new RegExp('(?<![a-z0-9])' + esc + '(?![a-z0-9])');
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
  const els = [];
  while (w.nextNode()) els.push(w.currentNode);
  for (const el of els) {
    const own = Array.from(el.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent).join(' ');
    const t = ((el.innerText !== undefined && el.children.length === 0) ? el.innerText : own).replace(/\s+/g,' ').trim().toLowerCase();
    if (!re.test(t)) continue;
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    if (r.width < 1 || r.height < 1 || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) continue;
    if (el.checkVisibility && !el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})) continue;
    count++;
  }
  return count;
}
"""


@dataclass
class RenderResult:
    ok: bool
    viewport: Viewport
    png_path: str | None = None
    width: int = 0
    height: int = 0
    error: str | None = None
    error_kind: str | None = None  # timeout | crash | invalid
    texts: list[dict[str, Any]] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)
    blocked_requests: list[str] = field(default_factory=list)
    console_errors: list[str] = field(default_factory=list)
    duration_s: float = 0.0


async def _locate(page, step: TestStep):
    """Find a target by accessible role/name, placeholder, then visible text."""
    if step.placeholder:
        return page.get_by_placeholder(step.placeholder).first
    if step.role and step.text:
        return page.get_by_role(step.role, name=step.text).first
    if step.text:
        for role in ("button", "tab", "link", "radio", "menuitem", "option", "checkbox", "switch"):
            loc = page.get_by_role(role, name=step.text)
            if await loc.count() > 0:
                return loc.first
        return page.get_by_text(step.text).first
    raise ValueError("step has no target")


async def run_steps(page, steps: list[TestStep], timeout_ms: int = 3000) -> None:
    for st in steps:
        loc = await _locate(page, st)
        if st.action == "click":
            await loc.click(timeout=timeout_ms)
        elif st.action == "hover":
            await loc.hover(timeout=timeout_ms)
        elif st.action == "fill":
            await loc.fill(st.value or "", timeout=timeout_ms)
        elif st.action == "press":
            await loc.press(st.value or "Enter", timeout=timeout_ms)
        await page.wait_for_timeout(60)


def chromium_sandbox_enabled() -> bool:
    """Chromium's OS-level sandbox (Playwright disables it by default; we enable it).

    Set PIXELBENCH_CHROMIUM_SANDBOX=0 only where it cannot work (e.g. unprivileged
    containers without user namespaces) and rely on container isolation instead.
    """
    return os.environ.get("PIXELBENCH_CHROMIUM_SANDBOX", "1") not in ("0", "false", "no")


class Renderer:
    """Owns one Chromium instance; each render gets a disposable context."""

    def __init__(self, *, headless: bool = True):
        self.headless = headless
        self._pw = None
        self._browser = None

    async def __aenter__(self) -> "Renderer":
        from playwright.async_api import async_playwright

        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.launch(headless=self.headless, args=CHROMIUM_ARGS,
                                                       chromium_sandbox=chromium_sandbox_enabled())
        return self

    async def __aexit__(self, *exc) -> None:
        try:
            if self._browser:
                await self._browser.close()
        finally:
            if self._pw:
                await self._pw.stop()

    def environment(self) -> dict[str, Any]:
        return {
            "browser": "chromium",
            "browser_version": self._browser.version if self._browser else None,
            "os": f"{platform.system()} {platform.release()}",
            "python": platform.python_version(),
            "chromium_sandbox": chromium_sandbox_enabled(),
            "locale": "en-US",
            "timezone": "UTC",
            "fixed_time": FIXED_TIME_ISO,
            "reduced_motion": True,
            "animations": "frozen",
            "chromium_args": CHROMIUM_ARGS,
            "max_capture_height": MAX_CAPTURE_HEIGHT,
        }

    async def _context(self, vp: Viewport, blocked: list[str]):
        ctx = await self._browser.new_context(
            viewport={"width": vp.width, "height": vp.height},
            device_scale_factor=vp.device_scale_factor,
            locale="en-US",
            timezone_id="UTC",
            reduced_motion="reduce",
            color_scheme="light",
            service_workers="block",
            accept_downloads=False,
            java_script_enabled=True,
            bypass_csp=False,
        )

        async def guard(route):
            url = route.request.url
            if url.startswith(("data:", "blob:", "about:")):
                await route.continue_()
            else:
                blocked.append(url[:200])
                await route.abort("blockedbyclient")

        await ctx.route("**/*", guard)
        await ctx.add_init_script(INIT_SCRIPT)
        return ctx

    async def render(
        self,
        html: str,
        viewport: Viewport,
        out_png: Path | None,
        *,
        steps: list[TestStep] | None = None,
        timeout_s: float = 20.0,
        full_page: bool = True,
    ) -> RenderResult:
        res = RenderResult(ok=False, viewport=viewport)
        if len(html.encode("utf-8", "ignore")) > MAX_HTML_BYTES:
            res.error, res.error_kind = f"HTML exceeds {MAX_HTML_BYTES} bytes", "invalid"
            return res
        t0 = time.perf_counter()
        ctx = await self._context(viewport, res.blocked_requests)
        try:
            await asyncio.wait_for(self._render_inner(ctx, html, viewport, out_png, steps, full_page, res), timeout_s)
            res.ok = True
        except asyncio.TimeoutError:
            res.error, res.error_kind = f"render exceeded {timeout_s}s", "timeout"
        except Exception as e:  # noqa: BLE001 - untrusted page: any failure is a render failure
            res.error, res.error_kind = f"{type(e).__name__}: {e}"[:500], "crash"
        finally:
            try:
                await asyncio.wait_for(ctx.close(), 10)
            except Exception:  # noqa: BLE001
                pass
        res.duration_s = round(time.perf_counter() - t0, 3)
        return res

    async def _render_inner(self, ctx, html, vp, out_png, steps, full_page, res: RenderResult) -> None:
        page = await ctx.new_page()
        page.on("console", lambda m: res.console_errors.append(m.text[:300]) if m.type == "error" and len(res.console_errors) < 50 else None)
        page.on("pageerror", lambda e: res.console_errors.append(str(e)[:300]) if len(res.console_errors) < 50 else None)
        try:
            await page.clock.set_fixed_time(FIXED_TIME_ISO)
        except Exception:  # noqa: BLE001 - older Playwright
            pass
        await page.set_content(html, wait_until="load", timeout=15000)
        await page.add_style_tag(content=FREEZE_CSS)
        await page.evaluate("document.fonts ? document.fonts.ready.then(() => true) : true")
        if steps:
            await run_steps(page, steps)
        await page.wait_for_timeout(120)
        data = await page.evaluate(EXTRACT_JS)
        res.texts, res.stats = data["texts"], data["stats"]
        if out_png is not None:
            out_png.parent.mkdir(parents=True, exist_ok=True)
            h = min(max(int(data["stats"].get("scroll_height") or vp.height), vp.height), MAX_CAPTURE_HEIGHT) if full_page else vp.height
            await page.screenshot(path=str(out_png), clip={"x": 0, "y": 0, "width": vp.width, "height": h},
                                  full_page=full_page, animations="disabled", caret="hide")
            res.png_path, res.width, res.height = str(out_png), int(vp.width * vp.device_scale_factor), int(h * vp.device_scale_factor)

    async def run_functional(self, html: str, viewport: Viewport, tests, timeout_s: float = 20.0) -> list[dict[str, Any]]:
        """Run declarative functional tests; each test gets a fresh page."""
        results = []
        for t in tests:
            blocked: list[str] = []
            ctx = await self._context(viewport, blocked)
            entry = {"name": t.name, "passed": False, "detail": None}
            try:
                async def go():
                    page = await ctx.new_page()
                    await page.set_content(html, wait_until="load", timeout=15000)
                    await page.add_style_tag(content=FREEZE_CSS)
                    await run_steps(page, t.steps)
                    await page.wait_for_timeout(150)
                    fails = []
                    for ex in t.expect:
                        n = await page.evaluate(VISIBLE_TEXT_JS, ex.text)
                        if ex.type == "text_visible" and n == 0:
                            fails.append(f"expected visible: {ex.text!r}")
                        elif ex.type == "text_hidden" and n > 0:
                            fails.append(f"expected hidden: {ex.text!r}")
                        elif ex.type == "count_text_visible" and n != ex.count:
                            fails.append(f"expected {ex.count} x {ex.text!r}, saw {n}")
                    return fails
                fails = await asyncio.wait_for(go(), timeout_s)
                entry["passed"] = not fails
                entry["detail"] = "; ".join(fails) or "ok"
            except Exception as e:  # noqa: BLE001
                entry["detail"] = f"{type(e).__name__}: {str(e)[:200]}"
            finally:
                try:
                    await asyncio.wait_for(ctx.close(), 10)
                except Exception:  # noqa: BLE001
                    pass
            results.append(entry)
        return results
