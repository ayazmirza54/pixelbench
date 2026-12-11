"""Seeded design-token synthesis: palettes, type, spacing, radii, shadows.

Everything derives from a ``random.Random`` instance so a seed fully determines
the visual system. Colours are built in HSL around one brand hue with tinted
neutrals, which keeps generated interfaces coherent instead of arbitrary.
"""

from __future__ import annotations

import colorsys
import random
from dataclasses import dataclass

SANS = [
    "Arial, 'Liberation Sans', Helvetica, sans-serif",
    "Verdana, 'DejaVu Sans', sans-serif",
    "Tahoma, 'DejaVu Sans', sans-serif",
    "'Trebuchet MS', 'DejaVu Sans', sans-serif",
]
SERIF = [
    "Georgia, 'DejaVu Serif', serif",
    "'Times New Roman', 'Liberation Serif', serif",
]
MONO = [
    "'Courier New', 'Liberation Mono', monospace",
    "Consolas, 'DejaVu Sans Mono', monospace",
]


def hsl(h: float, s: float, l: float) -> str:
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, max(0, min(1, l / 100)), max(0, min(1, s / 100)))
    return "#{:02x}{:02x}{:02x}".format(round(r * 255), round(g * 255), round(b * 255))


@dataclass
class Tokens:
    dark: bool
    hue: float
    bg: str
    surface: str
    surface2: str
    border: str
    text: str
    muted: str
    brand: str
    brand_soft: str
    on_brand: str
    accent: str
    success: str
    danger: str
    warning: str
    font_body: str
    font_head: str
    font_mono: str
    radius: int
    radius_sm: int
    unit: int
    shadow: str
    base_size: int
    head_weight: int

    def chart_colors(self) -> list[str]:
        return [self.brand, self.accent, self.success, self.warning, self.muted]

    def css_vars(self) -> str:
        return (
            f"--bg:{self.bg};--surface:{self.surface};--surface2:{self.surface2};"
            f"--border:{self.border};--text:{self.text};--muted:{self.muted};"
            f"--brand:{self.brand};--brand-soft:{self.brand_soft};--on-brand:{self.on_brand};"
            f"--accent:{self.accent};--success:{self.success};--danger:{self.danger};"
            f"--warning:{self.warning};--r:{self.radius}px;--rs:{self.radius_sm}px;"
            f"--u:{self.unit}px;--shadow:{self.shadow};"
        )


def make_tokens(rng: random.Random, *, dark: bool | None = None, head: str | None = None) -> Tokens:
    if dark is None:
        dark = rng.random() < 0.45
    hue = rng.choice([212, 228, 248, 262, 280, 330, 350, 12, 28, 152, 168, 190]) + rng.uniform(-6, 6)
    sat = rng.uniform(62, 82)
    accent_hue = hue + rng.choice([35, 150, 180, 200, -40])
    tint = rng.uniform(6, 16)
    if dark:
        bg = hsl(hue, tint, rng.uniform(5, 8))
        surface = hsl(hue, tint, 11)
        surface2 = hsl(hue, tint, 15)
        border = hsl(hue, tint, 21)
        text = hsl(hue, 10, 94)
        muted = hsl(hue, 8, 62)
        brand = hsl(hue, sat, rng.uniform(58, 66))
        brand_soft = hsl(hue, sat * 0.6, 20)
    else:
        bg = hsl(hue, tint, rng.uniform(96, 98.5))
        surface = "#ffffff"
        surface2 = hsl(hue, tint, 94)
        border = hsl(hue, tint, 88)
        text = hsl(hue, 22, 12)
        muted = hsl(hue, 10, 42)
        brand = hsl(hue, sat, rng.uniform(46, 54))
        brand_soft = hsl(hue, sat * 0.8, 93)
    on_brand = "#ffffff" if not dark or rng.random() < 0.5 else hsl(hue, 30, 8)
    shadow = rng.choice([
        "none",
        "0 1px 2px rgba(0,0,0,.06), 0 4px 12px rgba(0,0,0,.06)",
        "0 10px 30px rgba(0,0,0,.10)",
    ])
    if dark:
        shadow = "none" if shadow == "none" else "0 8px 24px rgba(0,0,0,.35)"
    return Tokens(
        dark=dark,
        hue=hue,
        bg=bg,
        surface=surface,
        surface2=surface2,
        border=border,
        text=text,
        muted=muted,
        brand=brand,
        brand_soft=brand_soft,
        on_brand=on_brand,
        accent=hsl(accent_hue, sat * 0.85, 56 if dark else 50),
        success=hsl(146, 55, 48 if dark else 40),
        danger=hsl(356, 70, 60 if dark else 50),
        warning=hsl(38, 90, 56 if dark else 48),
        font_body=rng.choice(SANS),
        font_head=head or rng.choice(SANS + SERIF[:1]),
        font_mono=rng.choice(MONO),
        radius=rng.choice([0, 6, 10, 14, 18]),
        radius_sm=rng.choice([0, 4, 6, 8]),
        unit=rng.choice([4, 4, 8]),
        shadow=shadow,
        base_size=rng.choice([14, 15, 16]),
        head_weight=rng.choice([600, 700, 800]),
    )
