"""Challenge generation: seeds -> challenge bundles on disk.

Bundle layout (``benchmarks/<split>/<ID>/``)::

    challenge.json        full metadata incl. hidden tests (never sent to models)
    reference.html        reference implementation (never sent to models)
    reference-<vp>.png    reference screenshot per viewport (sent to models)
    state-<name>.png      interactive-state screenshots (sent in interactive mode)
    dom-<vp>.json         reference DOM text boxes/styles (hidden, used for scoring)
"""

from __future__ import annotations

import hashlib
import json
import random
import re
from pathlib import Path

from pixelbench import BENCHMARK_VERSION
from pixelbench.config import MANIFEST_DIR, PRIVATE_DIR, PUBLIC_DIR
from pixelbench.schemas import Challenge, ComponentMeta

from .templates import REGISTRY

GENERATOR_VERSION = "gen-1.0"

# The core public development suite: one fixed seed per template.
CORE_SUITE: list[tuple[str, int]] = [
    ("landing_hero", 1001), ("landing_pricing", 1002), ("landing_editorial", 1003), ("landing_storefront", 1004),
    ("dash_kpi", 2001), ("dash_analytics", 2002), ("dash_infra", 2003), ("dash_finance", 2004),
    ("mobile_music", 3001), ("mobile_banking", 3002), ("mobile_fitness", 3003), ("mobile_messaging", 3004),
    ("desktop_terminal", 4001), ("desktop_files", 4002), ("desktop_ide", 4003),
    ("game_settings", 5001), ("game_inventory", 5002), ("game_character_select", 5003), ("game_skilltree", 5004),
    ("exp_brutalist", 6001), ("exp_bento", 6002), ("exp_glass", 6003),
]


def build(template: str, seed: int, *, difficulty: int | None = None, split: str = "public",
          challenge_id: str | None = None) -> tuple[Challenge, str]:
    tpl = REGISTRY[template]
    d = difficulty or tpl.difficulty
    rng = random.Random(f"{template}:{seed}:{d}")
    b = tpl.fn(rng, d)
    cid = challenge_id or f"PBG-{template}-{seed}"
    ch = Challenge(
        id=cid, title=b.title, category=tpl.category, difficulty=d, seed=seed, split=split,
        template=template, generator_version=GENERATOR_VERSION, viewports=b.viewports,
        interaction_description=b.interaction, states=b.states,
        components=[ComponentMeta(kind=k) for k in b.components],
        functional_tests=b.tests, tags=b.tags,
        eval_config={"html_sha256": hashlib.sha256(b.html.encode()).hexdigest()},
    )
    return ch, b.html


def split_dir(split: str) -> Path:
    return PUBLIC_DIR if split == "public" else PRIVATE_DIR


def challenge_dir(ch_id: str, split: str = "public") -> Path:
    return split_dir(split) / ch_id


async def render_bundle(ch: Challenge, html: str, out: Path, renderer) -> Challenge:
    """Render reference screenshots, state screenshots and hidden DOM metadata."""
    out.mkdir(parents=True, exist_ok=True)
    (out / "reference.html").write_text(html, encoding="utf-8")
    expected: list[str] = []
    for vp in ch.viewports:
        r = await renderer.render(html, vp, out / f"reference-{vp.name}.png")
        if not r.ok:
            raise RuntimeError(f"reference render failed for {ch.id}/{vp.name}: {r.error}")
        (out / f"dom-{vp.name}.json").write_text(json.dumps({"texts": r.texts, "stats": r.stats}), encoding="utf-8")
        if vp is ch.viewports[0]:
            expected = [t["text"] for t in r.texts]
    for st in ch.states:
        name = f"state-{st.name}.png"
        r = await renderer.render(html, ch.viewports[0], out / name, steps=st.steps)
        if not r.ok:
            raise RuntimeError(f"state render failed for {ch.id}/{st.name}: {r.error}")
        st.screenshot = name
    if ch.functional_tests:
        results = await renderer.run_functional(html, ch.viewports[0], ch.functional_tests)
        bad = [x for x in results if not x["passed"]]
        if bad:
            raise RuntimeError(f"reference fails its own functional tests ({ch.id}): {bad}")
    ch.expected_text = expected
    ch.eval_config["renderer_env"] = renderer.environment()
    (out / "challenge.json").write_text(ch.model_dump_json(indent=2), encoding="utf-8")
    return ch


async def generate_core(renderer, only: list[str] | None = None) -> list[Challenge]:
    out = []
    for i, (tpl, seed) in enumerate(CORE_SUITE, start=1):
        cid = f"PB-{i:03d}"
        if only and cid not in only:
            continue
        ch, html = build(tpl, seed, challenge_id=cid)
        out.append(await render_bundle(ch, html, challenge_dir(cid), renderer))
    write_manifest("core", [c for c in load_all("public") if c.id.startswith("PB-")])
    return out


async def generate_random(renderer, seed: int, count: int, split: str = "public") -> list[Challenge]:
    """Procedurally sample templates and difficulties from a master seed."""
    rng = random.Random(seed)
    names = sorted(REGISTRY)
    out = []
    for i in range(count):
        tpl = rng.choice(names)
        base = REGISTRY[tpl].difficulty
        d = max(1, min(5, base + rng.choice([-1, 0, 0, 1])))
        s = rng.randrange(1, 10**9)
        prefix = "PBG" if split == "public" else "PBP"
        cid = f"{prefix}-{seed}-{i + 1:03d}"
        ch, html = build(tpl, s, difficulty=d, split=split, challenge_id=cid)
        out.append(await render_bundle(ch, html, challenge_dir(cid, split), renderer))
    write_manifest(f"generated-{seed}" if split == "public" else f"private-{seed}", out, split=split)
    return out


def write_manifest(name: str, challenges: list[Challenge], split: str = "public") -> Path:
    target = MANIFEST_DIR if split == "public" else PRIVATE_DIR
    target.mkdir(parents=True, exist_ok=True)
    data = {
        "suite": name,
        "benchmark_version": BENCHMARK_VERSION,
        "generator_version": GENERATOR_VERSION,
        "split": split,
        "challenges": [
            {"id": c.id, "template": c.template, "seed": c.seed, "category": c.category.value,
             "difficulty": c.difficulty, "sha256": c.eval_config.get("html_sha256")}
            for c in sorted(challenges, key=lambda c: c.id)
        ],
    }
    p = target / f"{name}.json"
    p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return p


def load_challenge(ch_id: str) -> tuple[Challenge, Path]:
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", ch_id):
        raise KeyError(ch_id)
    for base in (PUBLIC_DIR, PRIVATE_DIR):
        p = base / ch_id / "challenge.json"
        if p.exists():
            return Challenge.model_validate_json(p.read_text(encoding="utf-8")), p.parent
    raise KeyError(ch_id)


def load_all(split: str = "public") -> list[Challenge]:
    base = split_dir(split)
    if not base.exists():
        return []
    out = []
    for p in sorted(base.glob("*/challenge.json")):
        out.append(Challenge.model_validate_json(p.read_text(encoding="utf-8")))
    return out


def load_suite(name: str) -> list[str]:
    for base in (MANIFEST_DIR, PRIVATE_DIR):
        p = base / f"{name}.json"
        if p.exists():
            return [c["id"] for c in json.loads(p.read_text(encoding="utf-8"))["challenges"]]
    raise KeyError(f"unknown suite {name!r}")


async def import_html(renderer, html_path: Path, *, challenge_id: str, title: str, category: str, difficulty: int,
                      viewports, split: str = "public") -> Challenge:
    """Import a hand-made HTML/CSS design as a challenge."""
    html = html_path.read_text(encoding="utf-8")
    ch = Challenge(
        id=challenge_id, title=title, category=category, difficulty=difficulty, seed=0, split=split,
        template="imported", generator_version="import", viewports=viewports, source="imported",
        eval_config={"html_sha256": hashlib.sha256(html.encode()).hexdigest()},
    )
    return await render_bundle(ch, html, challenge_dir(challenge_id, split), renderer)
