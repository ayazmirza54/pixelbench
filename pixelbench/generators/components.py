"""Reusable HTML/SVG building blocks and seeded content for generated challenges.

All graphics (icons, charts, illustrations) are original geometric SVG drawn
here so challenges need no external assets and render offline.
"""

from __future__ import annotations

import math
import random
from html import escape

# ----------------------------------------------------------------- content banks
_SYL_A = ["Nor", "Vel", "Ka", "Lumi", "Octa", "Brix", "Quan", "Sola", "Hexa", "Mira", "Tera", "Zeno", "Arc", "Fen", "Ori", "Pyx"]
_SYL_B = ["vex", "ra", "dio", "flow", "line", "gate", "nest", "base", "loop", "grid", "form", "cast", "mint", "pulse", "stack", "wave"]
FIRST = ["Ava", "Noah", "Mila", "Leo", "Zara", "Ibrahim", "Sofia", "Kenji", "Amara", "Lucas", "Priya", "Mateo", "Hana", "Omar", "Elena", "Tomas", "Aisha", "Felix", "Yuna", "Dario"]
LAST = ["Okafor", "Lindqvist", "Moreau", "Tanaka", "Haddad", "Silva", "Novak", "Reyes", "Kowalski", "Mensah", "Larsen", "Khan", "Ferreira", "Ito", "Byrne", "Costa"]
VERBS = ["Ship", "Build", "Scale", "Design", "Automate", "Launch", "Measure", "Secure", "Plan", "Grow"]
OBJECTS = ["infrastructure", "workflows", "products", "pipelines", "teams", "experiments", "payments", "data", "releases", "insights"]
ADJ = ["faster", "with confidence", "without the chaos", "at any scale", "in minutes", "together", "beautifully", "on autopilot"]
FEATURES = ["Unlimited projects", "Priority support", "Custom domains", "Audit logs", "SSO & SAML", "Advanced analytics", "API access", "Team roles", "99.99% uptime SLA", "Daily backups", "Usage alerts", "Role-based access"]
CITIES = ["Lisbon", "Osaka", "Nairobi", "Montreal", "Oslo", "Bogotá", "Seoul", "Tallinn", "Accra", "Porto", "Kyoto", "Austin"]
SERVICES = ["api-gateway", "auth", "billing", "search", "ingest", "scheduler", "notifier", "cdn-edge", "postgres-main", "redis-cache", "worker-pool", "media"]
TICKERS = ["NRVX", "KALM", "OCTA", "BRXN", "SOLA", "MIRA", "ZENO", "PYXL", "FENR", "ORIX"]
ITEMS = ["Ember Blade", "Frost Ward", "Void Lantern", "Sunforged Helm", "Wyrm Scale", "Echo Ring", "Storm Bow", "Ash Tome", "Iron Bulwark", "Glass Dagger", "Moon Elixir", "Rune Shard"]
SKILLS = ["Ignite", "Tempest", "Bulwark", "Quickstep", "Overload", "Mend", "Shatter", "Focus", "Rally", "Phase", "Surge", "Anchor"]
FILES = ["roadmap.pdf", "brand-kit.zip", "q3-report.xlsx", "hero.png", "notes.md", "invoice-0423.pdf", "demo.mp4", "schema.sql", "logo.svg", "budget.csv", "interview.m4a", "deck.key"]
GENRES = ["Synthwave", "Lo-fi", "Ambient", "Indie", "Jazz", "House"]
SONG_A = ["Neon", "Quiet", "Paper", "Velvet", "Static", "Golden", "Distant", "Hollow", "Silver"]
SONG_B = ["Harbor", "Engines", "Skylines", "Rivers", "Signals", "Gardens", "Echoes", "Meridian", "Tides"]


def brand_name(rng: random.Random) -> str:
    return rng.choice(_SYL_A) + rng.choice(_SYL_B)


def person(rng: random.Random) -> str:
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


def headline(rng: random.Random) -> str:
    return f"{rng.choice(VERBS)} {rng.choice(OBJECTS)} {rng.choice(ADJ)}"


def money(v: float, cur: str = "$") -> str:
    return f"{cur}{v:,.2f}" if abs(v) < 1000 else f"{cur}{v:,.0f}"


def sample(rng: random.Random, seq, k):
    return rng.sample(list(seq), k)


def series(rng: random.Random, n: int, start: float = 50, vol: float = 8, drift: float = 0.6) -> list[float]:
    out, v = [], start
    for _ in range(n):
        v = max(4.0, v + rng.uniform(-vol, vol) + drift)
        out.append(round(v, 1))
    return out


# ----------------------------------------------------------------- icons
_ICON_PATHS = {
    "home": "M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z",
    "chart": "M4 20V10M10 20V4M16 20v-7M22 20H2",
    "user": "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c1-4 4-6 8-6s7 2 8 6",
    "settings": "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2",
    "search": "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM21 21l-5-5",
    "bell": "M6 16V11a6 6 0 1 1 12 0v5l2 2H4zM10 21h4",
    "folder": "M3 6a1 1 0 0 1 1-1h6l2 2h8a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z",
    "file": "M6 2h8l5 5v14a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1zM14 2v5h5",
    "play": "M7 4l13 8-13 8z",
    "pause": "M7 4h4v16H7zM14 4h4v16h-4z",
    "prev": "M18 5L8 12l10 7zM6 5v14",
    "next": "M6 5l10 7-10 7zM18 5v14",
    "heart": "M12 20s-8-5-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 9c0 6-8 11-8 11z",
    "star": "M12 3l2.8 5.8 6.2.9-4.5 4.4 1 6.2L12 17.4l-5.5 2.9 1-6.2L3 9.7l6.2-.9z",
    "bolt": "M13 2L4 14h7l-1 8 9-12h-7z",
    "shield": "M12 2l8 3v6c0 5-3.5 9-8 11-4.5-2-8-6-8-11V5z",
    "card": "M3 6h18v12H3zM3 10h18",
    "message": "M4 4h16v12H8l-4 4z",
    "grid": "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
    "plus": "M12 5v14M5 12h14",
    "arrow": "M5 12h14M13 6l6 6-6 6",
    "check": "M5 12l5 5 9-10",
    "send": "M3 12l18-8-7 18-3-7z",
    "cart": "M3 4h3l2 11h11l2-8H7M10 20a1 1 0 1 0 0-.01M18 20a1 1 0 1 0 0-.01",
    "terminal": "M4 6l6 6-6 6M12 18h8",
    "code": "M8 7l-5 5 5 5M16 7l5 5-5 5",
    "git": "M6 3v12M6 15a3 3 0 1 0 0 .01M18 9a3 3 0 1 0 0-.01M18 9c0 4-6 3-12 6",
    "flame": "M12 22c4 0 7-3 7-7 0-5-5-7-5-12-3 2-6 6-6 9-1-1-2-2-2-4-1 2-1 4-1 7 0 4 3 7 7 7z",
    "clock": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 3",
    "wallet": "M3 7h16a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H3zM3 7l12-4v4M16 13h2",
}


def icon(name: str, size: int = 18, color: str = "currentColor", stroke: float = 2) -> str:
    d = _ICON_PATHS[name]
    fill = color if name in ("play", "pause", "prev", "next", "star", "bolt", "heart") else "none"
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="{fill}" stroke="{color}" '
        f'stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f'<path d="{d}"/></svg>'
    )


def avatar(name: str, color: str, size: int = 32, fg: str = "#fff") -> str:
    ini = "".join(p[0] for p in name.split()[:2]).upper()
    return (
        f'<div style="width:{size}px;height:{size}px;border-radius:50%;background:{color};color:{fg};'
        f'display:flex;align-items:center;justify-content:center;font-size:{max(10, size // 2.6):.0f}px;'
        f'font-weight:700;flex:none">{escape(ini)}</div>'
    )


# ----------------------------------------------------------------- charts
def line_chart(values: list[float], w: int, h: int, color: str, *, fill: bool = True, grid: str | None = None,
               stroke: float = 2.5, extra: list[tuple[list[float], str]] | None = None) -> str:
    allv = values + [v for s, _ in (extra or []) for v in s]
    lo, hi = min(allv), max(allv)
    span = (hi - lo) or 1
    pad = 6

    def pts(vals):
        n = len(vals) - 1 or 1
        return [(pad + i * (w - 2 * pad) / n, pad + (h - 2 * pad) * (1 - (v - lo) / span)) for i, v in enumerate(vals)]

    out = [f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="display:block">']
    if grid:
        for i in range(1, 4):
            y = h * i / 4
            out.append(f'<line x1="0" x2="{w}" y1="{y:.1f}" y2="{y:.1f}" stroke="{grid}" stroke-width="1"/>')
    for vals, col in [(values, color)] + list(extra or []):
        p = pts(vals)
        path = " ".join(f"{x:.1f},{y:.1f}" for x, y in p)
        if fill and vals is values:
            area = f"{p[0][0]:.1f},{h} " + path + f" {p[-1][0]:.1f},{h}"
            out.append(f'<polygon points="{area}" fill="{col}" fill-opacity="0.14"/>')
        out.append(f'<polyline points="{path}" fill="none" stroke="{col}" stroke-width="{stroke}" stroke-linejoin="round" stroke-linecap="round"/>')
    out.append("</svg>")
    return "".join(out)


def bar_chart(values: list[float], w: int, h: int, color: str, *, labels: list[str] | None = None,
              label_color: str = "#888", highlight: int | None = None, hl_color: str | None = None,
              radius: int = 3, gap: float = 0.35) -> str:
    hi = max(values) or 1
    n = len(values)
    lab_h = 18 if labels else 0
    bw = w / n
    out = [f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="display:block">']
    for i, v in enumerate(values):
        bh = (h - lab_h - 4) * v / hi
        x = i * bw + bw * gap / 2
        col = hl_color if highlight == i and hl_color else color
        out.append(f'<rect x="{x:.1f}" y="{h - lab_h - bh:.1f}" width="{bw * (1 - gap):.1f}" height="{bh:.1f}" rx="{radius}" fill="{col}"/>')
        if labels:
            out.append(f'<text x="{x + bw * (1 - gap) / 2:.1f}" y="{h - 4}" font-size="11" text-anchor="middle" fill="{label_color}">{escape(labels[i])}</text>')
    out.append("</svg>")
    return "".join(out)


def donut(parts: list[float], colors: list[str], size: int = 140, width: int = 18, track: str = "#eee",
          center: str = "", center_color: str = "#111", sub: str = "", sub_color: str = "#888") -> str:
    r = (size - width) / 2
    c = 2 * math.pi * r
    total = sum(parts) or 1
    out = [f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}" style="display:block">',
           f'<circle cx="{size/2}" cy="{size/2}" r="{r:.1f}" fill="none" stroke="{track}" stroke-width="{width}"/>']
    off = 0.0
    for p, col in zip(parts, colors):
        seg = c * p / total
        out.append(
            f'<circle cx="{size/2}" cy="{size/2}" r="{r:.1f}" fill="none" stroke="{col}" stroke-width="{width}" '
            f'stroke-dasharray="{seg:.2f} {c - seg:.2f}" stroke-dashoffset="{-off:.2f}" transform="rotate(-90 {size/2} {size/2})"/>'
        )
        off += seg
    if center:
        out.append(f'<text x="50%" y="{size/2 + (0 if sub else 6)}" text-anchor="middle" font-size="{size//6}" font-weight="700" fill="{center_color}">{escape(center)}</text>')
    if sub:
        out.append(f'<text x="50%" y="{size/2 + size//7}" text-anchor="middle" font-size="{max(10, size//13)}" fill="{sub_color}">{escape(sub)}</text>')
    out.append("</svg>")
    return "".join(out)


def ring(pct: float, color: str, size: int, width: int, track: str) -> str:
    return donut([pct, 1 - pct], [color, "transparent"], size=size, width=width, track=track)


def art(rng: random.Random, w: int, h: int, colors: list[str], radius: int = 0) -> str:
    """Original abstract geometric illustration (used for album art, hero images)."""
    out = [f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="display:block;border-radius:{radius}px">',
           f'<rect width="{w}" height="{h}" fill="{colors[0]}"/>']
    for i in range(rng.randint(3, 6)):
        col = colors[1 + i % (len(colors) - 1)]
        kind = rng.choice(["circle", "rect", "tri"])
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        s = rng.uniform(min(w, h) * 0.2, min(w, h) * 0.7)
        op = rng.uniform(0.55, 0.95)
        if kind == "circle":
            out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{s/2:.0f}" fill="{col}" fill-opacity="{op:.2f}"/>')
        elif kind == "rect":
            out.append(f'<rect x="{x - s/2:.0f}" y="{y - s/2:.0f}" width="{s:.0f}" height="{s*0.6:.0f}" fill="{col}" fill-opacity="{op:.2f}" transform="rotate({rng.randint(-30, 30)} {x:.0f} {y:.0f})"/>')
        else:
            out.append(f'<polygon points="{x:.0f},{y - s/2:.0f} {x + s/2:.0f},{y + s/2:.0f} {x - s/2:.0f},{y + s/2:.0f}" fill="{col}" fill-opacity="{op:.2f}"/>')
    out.append("</svg>")
    return "".join(out)


def page(title: str, css: str, body: str, tokens=None, script: str = "") -> str:
    root = f":root{{{tokens.css_vars()}}}" if tokens is not None else ""
    base = (
        "*{box-sizing:border-box;margin:0;padding:0}"
        "html,body{min-height:100%}"
        "button{font:inherit;border:0;background:none;color:inherit;cursor:pointer}"
        "input{font:inherit;color:inherit}"
        "svg{flex:none}"
    )
    js = f"<script>{script}</script>" if script else ""
    return (
        "<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        f"<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><title>{escape(title)}</title>"
        f"<style>{root}{base}{css}</style></head><body>{body}{js}</body></html>"
    )
