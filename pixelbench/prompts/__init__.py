"""Versioned benchmark prompts."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from pixelbench import PROMPT_VERSION

_DIR = Path(__file__).parent


@lru_cache
def sections(version: str = PROMPT_VERSION) -> dict[str, str]:
    text = (_DIR / f"{version}.md").read_text(encoding="utf-8")
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    out: dict[str, str] = {}
    for block in re.split(r"^## ", text, flags=re.M)[1:]:
        name, _, body = block.partition("\n")
        out[name.strip()] = body.strip()
    return out


def build_prompt(challenge, mode: str, *, previous_code: str | None = None, version: str = PROMPT_VERSION) -> tuple[str, str]:
    """Return (system, user_text). Only public challenge information is used."""
    s = sections(version)
    vp = challenge.viewports[0]
    parts = [s["base"], s["constraints"].format(viewport=f"{vp.width}x{vp.height}", dpr=vp.device_scale_factor)]
    if mode == "responsive" and len(challenge.viewports) > 1:
        parts.append(s["responsive"].format(viewports=", ".join(f"{v.name} {v.width}x{v.height}" for v in challenge.viewports)))
    if mode == "interactive" and challenge.interaction_description:
        states = "\n".join(f"- {st.name}: {st.description}" for st in challenge.states) or "- (none)"
        parts.append(s["interactive"].format(interaction=challenge.interaction_description, states=states))
    if previous_code is not None:
        parts.append(s["self_correction"].format(previous_code=previous_code))
    return s["system"], "\n\n".join(parts)


def extract_html(text: str) -> str | None:
    """Pull the HTML document out of a model response."""
    blocks = re.findall(r"```(?:html|HTML)?[ \t]*\n(.*?)```", text, flags=re.S)
    blocks = [b for b in blocks if "<" in b]
    if blocks:
        return max(blocks, key=len).strip()
    m = re.search(r"(<!DOCTYPE html.*|<html.*)", text, flags=re.S | re.I)
    if m:
        return m.group(1).strip()
    return text.strip() if re.search(r"<(div|body|main|section)\b", text, re.I) else None
