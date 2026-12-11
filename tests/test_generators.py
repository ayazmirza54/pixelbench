import json

import pytest

from pixelbench.generators import CORE_SUITE, REGISTRY, build, load_all, load_challenge
from pixelbench.prompts import build_prompt


def test_core_suite_coverage():
    assert len(CORE_SUITE) >= 20
    cats = {REGISTRY[t].category for t, _ in CORE_SUITE}
    assert cats == {"landing", "dashboard", "mobile", "desktop", "gaming", "experimental"}
    assert {REGISTRY[t].difficulty for t, _ in CORE_SUITE} == {1, 2, 3, 4, 5}


@pytest.mark.parametrize("name", sorted(REGISTRY))
def test_generation_is_deterministic(name):
    a = build(name, 123)
    b = build(name, 123)
    assert a[1] == b[1]
    assert a[0].model_dump() == b[0].model_dump()
    c = build(name, 124)
    assert c[1] != a[1], "different seeds must change the design"


@pytest.mark.parametrize("name", sorted(REGISTRY))
@pytest.mark.parametrize("d", [1, 3, 5])
def test_templates_build_at_all_difficulties(name, d):
    ch, html = build(name, 7, difficulty=d)
    assert ch.difficulty == d
    assert html.startswith("<!DOCTYPE html>")
    assert "http://" not in html and "https://" not in html, "challenges must not reference external assets"


def test_public_view_hides_hidden_fields(public_dir):
    ch, _ = load_challenge("PB-002")
    pv = ch.public_view()
    assert "functional_tests" not in pv and "expected_text" not in pv and "components" not in pv
    assert ch.functional_tests, "pricing challenge has hidden tests"


def test_prompt_contains_no_hidden_information(public_dir):
    for ch in load_all("public"):
        for mode in ("one-shot", "interactive", "responsive"):
            _, prompt = build_prompt(ch, mode)
            for t in ch.functional_tests:
                assert t.name not in prompt
            assert "reference.html" not in prompt
            assert ch.template not in prompt


def test_bundles_are_complete(public_dir):
    for ch in load_all("public"):
        d = public_dir / ch.id
        for vp in ch.viewports:
            assert (d / f"reference-{vp.name}.png").exists()
            dom = json.loads((d / f"dom-{vp.name}.json").read_text())
            assert dom["texts"], f"{ch.id} has no text"
        for st in ch.states:
            assert st.screenshot and (d / st.screenshot).exists()
        assert ch.expected_text
