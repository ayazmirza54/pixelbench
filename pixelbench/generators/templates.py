"""Challenge templates. Each template is a seeded function producing a complete,
self-contained HTML document plus hidden metadata (components, functional tests).

``d`` is the difficulty level (1-5); templates scale density/complexity with it,
so the same template can produce challenges at several levels.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from html import escape
from typing import Callable

from pixelbench.schemas import ChallengeState, ComponentMeta, FunctionalTest, TestExpectation, TestStep, Viewport

from . import components as C
from .tokens import MONO, SERIF, Tokens, hsl, make_tokens

DESKTOP = Viewport(name="desktop", width=1440, height=900)
LAPTOP = Viewport(name="laptop", width=1280, height=800)
MOBILE = Viewport(name="mobile", width=390, height=844)


@dataclass
class Built:
    title: str
    html: str
    viewports: list[Viewport]
    components: list[str] = field(default_factory=list)
    tests: list[FunctionalTest] = field(default_factory=list)
    states: list[ChallengeState] = field(default_factory=list)
    interaction: str | None = None
    tags: list[str] = field(default_factory=list)


@dataclass
class Template:
    name: str
    category: str
    difficulty: int
    fn: Callable[[random.Random, int], Built]


REGISTRY: dict[str, Template] = {}


def template(name: str, category: str, difficulty: int):
    def deco(fn):
        REGISTRY[name] = Template(name, category, difficulty, fn)
        return fn
    return deco


def _click(text: str) -> TestStep:
    return TestStep(action="click", text=text)


def _comps(*kinds: str) -> list[str]:
    return list(kinds)


# =============================================================== LANDING
@template("landing_hero", "landing", 1)
def landing_hero(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng)
    name = C.brand_name(rng)
    h1 = C.headline(rng)
    sub = f"{name} gives modern teams one calm place to {rng.choice(C.VERBS).lower()} {rng.choice(C.OBJECTS)}, review changes and move on."
    nav = C.sample(rng, ["Product", "Pricing", "Customers", "Docs", "Changelog", "Company"], 3 + min(d, 2))
    logos = [C.brand_name(rng) for _ in range(5)]
    align = "center" if rng.random() < 0.6 else "left"
    css = f"""
body{{background:var(--bg);color:var(--text);font-family:{t.font_body};font-size:{t.base_size}px}}
nav{{display:flex;align-items:center;justify-content:space-between;padding:24px 72px}}
.logo{{display:flex;gap:10px;align-items:center;font-weight:800;font-size:20px;font-family:{t.font_head}}}
.mark{{width:28px;height:28px;border-radius:var(--rs);background:var(--brand)}}
.links{{display:flex;gap:32px;color:var(--muted)}}
.cta-sm{{padding:10px 18px;border-radius:var(--rs);background:var(--text);color:var(--bg);font-weight:600}}
.hero{{max-width:980px;margin:96px {'auto' if align == 'center' else '72px'} 0;text-align:{align};padding:0 24px}}
.pill{{display:inline-block;padding:6px 14px;border-radius:999px;background:var(--brand-soft);color:var(--brand);font-size:13px;font-weight:600}}
h1{{font-family:{t.font_head};font-size:68px;line-height:1.05;margin:24px 0;font-weight:{t.head_weight};letter-spacing:-1.5px}}
.sub{{font-size:20px;color:var(--muted);line-height:1.5;max-width:640px;{'margin:0 auto' if align == 'center' else ''}}}
.btns{{display:flex;gap:14px;margin-top:40px;justify-content:{'center' if align == 'center' else 'flex-start'}}}
.b1{{padding:16px 28px;background:var(--brand);color:var(--on-brand);border-radius:var(--r);font-weight:700;font-size:16px}}
.b2{{padding:16px 28px;border:1px solid var(--border);border-radius:var(--r);font-weight:600;font-size:16px;background:var(--surface)}}
.logos{{display:flex;gap:56px;justify-content:center;margin-top:110px;color:var(--muted);font-weight:700;font-size:20px;opacity:.8}}
"""
    body = f"""
<nav><div class="logo"><div class="mark"></div>{name}</div>
<div class="links">{''.join(f'<span>{n}</span>' for n in nav)}</div><button class="cta-sm">Sign in</button></nav>
<section class="hero"><span class="pill">New · {name} {rng.randint(2, 9)}.0 is here</span>
<h1>{escape(h1)}</h1><p class="sub">{escape(sub)}</p>
<div class="btns"><button class="b1">Start free trial</button><button class="b2">Book a demo</button></div></section>
<div class="logos">{''.join(f'<span>{l}</span>' for l in logos)}</div>"""
    return Built(f"{name} hero", C.page(name, css, body, t), [DESKTOP], _comps("navbar", "hero", "button", "logo-strip"))


@template("landing_pricing", "landing", 2)
def landing_pricing(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng)
    name = C.brand_name(rng)
    tiers = ["Starter", "Team", "Scale"] + (["Enterprise"] if d >= 4 else [])
    base = sorted(rng.sample([9, 12, 19, 29, 39, 49, 79, 99, 149], len(tiers)))
    feats = C.sample(rng, C.FEATURES, 8)
    pop = 1
    cards = []
    for i, tier in enumerate(tiers):
        m, y = base[i], base[i] * 10
        fl = "".join(f'<li>{C.icon("check", 16, "var(--success)")}<span>{f}</span></li>' for f in feats[: 3 + i])
        cards.append(f"""<div class="card{' pop' if i == pop else ''}">{'<div class="badge">Most popular</div>' if i == pop else ''}
<h3>{tier}</h3><p class="desc">{escape(rng.choice(['For individuals getting started', 'For growing teams', 'For organizations at scale', 'For regulated industries']))}</p>
<div class="price"><span class="m">${m}</span><span class="y">${y}</span><small class="per-m">/month</small><small class="per-y">/year</small></div>
<button class="{'primary' if i == pop else 'ghost'}">Choose {tier}</button><ul>{fl}</ul></div>""")
    css = f"""
body{{background:var(--bg);color:var(--text);font-family:{t.font_body};font-size:{t.base_size}px;padding:40px 80px}}
header{{display:flex;justify-content:space-between;align-items:center}}
.logo{{font-weight:800;font-size:20px}}
.intro{{text-align:center;margin:56px 0 32px}}
h1{{font-family:{t.font_head};font-size:48px;font-weight:{t.head_weight};letter-spacing:-1px}}
.intro p{{color:var(--muted);margin-top:12px;font-size:18px}}
.toggle{{display:inline-flex;margin-top:28px;background:var(--surface2);border-radius:999px;padding:4px}}
.toggle button{{padding:10px 22px;border-radius:999px;font-weight:600;color:var(--muted)}}
.toggle button.on{{background:var(--surface);color:var(--text);box-shadow:var(--shadow)}}
.grid{{display:grid;grid-template-columns:repeat({len(tiers)},1fr);gap:24px;max-width:{360 * len(tiers)}px;margin:0 auto}}
.card{{position:relative;background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:32px;box-shadow:var(--shadow)}}
.card.pop{{border:2px solid var(--brand)}}
.badge{{position:absolute;top:-13px;left:32px;background:var(--brand);color:var(--on-brand);font-size:12px;font-weight:700;padding:4px 12px;border-radius:999px}}
h3{{font-size:20px}}.desc{{color:var(--muted);margin-top:6px;font-size:14px}}
.price{{margin:24px 0}}.price span{{font-size:44px;font-weight:800}}.price small{{color:var(--muted);margin-left:4px}}
.y,.per-y{{display:none}}body.annual .y,body.annual .per-y{{display:inline}}body.annual .m,body.annual .per-m{{display:none}}
.card button{{width:100%;padding:13px;border-radius:var(--rs);font-weight:700}}
.primary{{background:var(--brand);color:var(--on-brand)}}.ghost{{border:1px solid var(--border)!important;background:var(--surface2)}}
ul{{list-style:none;margin-top:24px;display:grid;gap:12px;font-size:14px}}li{{display:flex;gap:10px;align-items:center}}
"""
    body = f"""<header><div class="logo">{name}</div><span style="color:var(--muted)">Questions? Talk to sales</span></header>
<div class="intro"><h1>Simple, honest pricing</h1><p>Start free for 14 days. No credit card required.</p>
<div class="toggle"><button class="on" id="mo">Monthly</button><button id="an">Annual · save 17%</button></div></div>
<div class="grid">{''.join(cards)}</div>"""
    js = """const mo=document.getElementById('mo'),an=document.getElementById('an');
an.onclick=()=>{document.body.classList.add('annual');an.classList.add('on');mo.classList.remove('on')};
mo.onclick=()=>{document.body.classList.remove('annual');mo.classList.add('on');an.classList.remove('on')};"""
    tests = [
        FunctionalTest(name="annual toggle shows yearly prices", steps=[_click("Annual")],
                       expect=[TestExpectation(type="text_visible", text=f"${base[0] * 10}"),
                               TestExpectation(type="text_hidden", text=f"${base[0]}")]),
        FunctionalTest(name="monthly toggle restores monthly prices", steps=[_click("Annual"), _click("Monthly")],
                       expect=[TestExpectation(type="text_visible", text=f"${base[0]}")]),
    ]
    states = [ChallengeState(name="annual", description="After clicking the 'Annual' billing toggle.", steps=[_click("Annual")])]
    return Built(f"{name} pricing", C.page(name, css, body, t, js), [DESKTOP],
                 _comps("navbar", "segmented-toggle", "pricing-card", "feature-list"), tests, states,
                 "The Monthly/Annual toggle switches every plan price between the monthly and yearly amounts (yearly = 10x monthly) and highlights the active option.",
                 ["interactive"])


@template("landing_editorial", "landing", 3)
def landing_editorial(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng, dark=False, head=rng.choice(SERIF))
    mag = rng.choice(["The Meridian", "Northbound", "Ledger & Line", "Field Notes", "Quarterly Signal"])
    sections = ["World", "Technology", "Design", "Science", "Culture", "Opinion"]
    stories = [(rng.choice(sections), f"{rng.choice(['How', 'Why', 'When'])} {rng.choice(C.CITIES)} {rng.choice(['rebuilt its', 'rethought the', 'learned to love its'])} {rng.choice(['harbor', 'night markets', 'transit maps', 'libraries', 'rooftops'])}", C.person(rng)) for _ in range(3 + d)]
    lead = stories[0]
    css = f"""
body{{background:var(--bg);color:var(--text);font-family:{t.font_body};padding:0 64px 48px}}
.top{{display:flex;justify-content:space-between;font-size:13px;color:var(--muted);padding:14px 0;border-bottom:1px solid var(--border)}}
.mast{{text-align:center;font-family:{t.font_head};font-size:76px;font-weight:700;padding:26px 0 18px;letter-spacing:-1px}}
.secnav{{display:flex;justify-content:center;gap:36px;border-top:3px double var(--text);border-bottom:1px solid var(--text);padding:12px 0;font-size:13px;letter-spacing:2px;text-transform:uppercase;font-weight:700}}
.wrap{{display:grid;grid-template-columns:2fr 1fr;gap:48px;margin-top:36px}}
.kicker{{color:var(--brand);font-size:12px;letter-spacing:2px;text-transform:uppercase;font-weight:700}}
.lead h2{{font-family:{t.font_head};font-size:46px;line-height:1.08;margin:10px 0 14px}}
.lead p{{font-size:18px;line-height:1.6;color:var(--muted)}}
.by{{font-size:13px;margin-top:14px;font-weight:700}}
.figure{{margin-top:22px}}
aside h4{{font-size:12px;letter-spacing:2px;text-transform:uppercase;border-bottom:2px solid var(--text);padding-bottom:8px}}
.item{{display:flex;gap:14px;padding:16px 0;border-bottom:1px solid var(--border)}}
.num{{font-family:{t.font_head};font-size:34px;color:var(--brand);line-height:1}}
.item h5{{font-family:{t.font_head};font-size:19px;line-height:1.25}}
.row{{display:grid;grid-template-columns:repeat(3,1fr);gap:32px;margin-top:40px;border-top:1px solid var(--text);padding-top:24px}}
.row h3{{font-family:{t.font_head};font-size:24px;line-height:1.2;margin:8px 0}}
.row p{{color:var(--muted);line-height:1.5;font-size:15px}}
"""
    side = "".join(f'<div class="item"><span class="num">{i + 1}</span><div><h5>{escape(s[1])}</h5><div style="font-size:12px;color:var(--muted);margin-top:6px">{s[2]}</div></div></div>' for i, s in enumerate(stories[1:5]))
    row = "".join(f'<div>{C.art(rng, 380, 170, [t.surface2, t.brand, t.accent, t.text])}<div class="kicker" style="margin-top:14px">{s[0]}</div><h3>{escape(s[1])}</h3><p>Reporting by {s[2]}. A closer look at the people and decisions behind the change.</p></div>' for s in stories[1:4])
    body = f"""<div class="top"><span>Vol. {rng.randint(3, 40)} · No. {rng.randint(1, 52)}</span><span>Subscribe · Sign in</span></div>
<div class="mast">{mag}</div><div class="secnav">{''.join(f'<span>{s}</span>' for s in sections)}</div>
<div class="wrap"><article class="lead"><div class="kicker">{lead[0]}</div><h2>{escape(lead[1])}</h2>
<p>A decade of quiet experiments turned into one of the most studied urban stories of the year. We spent four months with the planners, residents and skeptics.</p>
<div class="by">By {lead[2]} · {rng.randint(6, 18)} min read</div><div class="figure">{C.art(rng, 830, 300, [t.surface2, t.brand, t.accent, t.warning])}</div></article>
<aside><h4>Most read</h4>{side}</aside></div><div class="row">{row}</div>"""
    return Built(f"{mag} front page", C.page(mag, css, body, t), [DESKTOP], _comps("masthead", "section-nav", "article", "ranked-list", "story-grid"), tags=["editorial"])


@template("landing_storefront", "landing", 4)
def landing_storefront(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng, dark=False)
    name = C.brand_name(rng)
    cats = C.sample(rng, ["New in", "Outerwear", "Knitwear", "Footwear", "Bags", "Home", "Ceramics", "Sale"], 6)
    prods = []
    for i in range(8):
        prods.append((f"{rng.choice(['Merino', 'Linen', 'Canvas', 'Wool', 'Stoneware', 'Leather'])} {rng.choice(['Overshirt', 'Tote', 'Runner', 'Cardigan', 'Mug Set', 'Scarf', 'Weekender', 'Throw'])}",
                      rng.choice([38, 48, 64, 85, 120, 145, 180, 210]), rng.random() < 0.3,
                      [hsl(t.hue + rng.randint(-40, 40), rng.randint(20, 50), rng.randint(70, 88)), hsl(t.hue + rng.randint(-60, 60), 45, rng.randint(35, 55))]))
    css = f"""
body{{background:var(--bg);color:var(--text);font-family:{t.font_body}}}
.bar{{background:var(--text);color:var(--bg);text-align:center;font-size:12px;padding:8px;letter-spacing:1px}}
nav{{display:flex;align-items:center;justify-content:space-between;padding:18px 48px;border-bottom:1px solid var(--border)}}
.logo{{font-family:{t.font_head};font-size:26px;font-weight:800;letter-spacing:-.5px}}
.nl{{display:flex;gap:28px;font-size:14px}}.icons{{display:flex;gap:18px;align-items:center}}
.cartc{{background:var(--brand);color:var(--on-brand);font-size:11px;border-radius:999px;padding:2px 7px;font-weight:700}}
.hero{{display:grid;grid-template-columns:1.1fr 1fr;margin:28px 48px;border-radius:var(--r);overflow:hidden;background:var(--brand-soft)}}
.hero .copy{{padding:56px}}.hero h1{{font-family:{t.font_head};font-size:52px;line-height:1.05;font-weight:{t.head_weight}}}
.hero p{{margin:16px 0 28px;color:var(--muted);font-size:17px;line-height:1.5}}
.hero button{{background:var(--text);color:var(--bg);padding:14px 26px;border-radius:var(--rs);font-weight:700}}
.chips{{display:flex;gap:10px;padding:0 48px;flex-wrap:wrap}}.chip{{border:1px solid var(--border);border-radius:999px;padding:8px 16px;font-size:14px;background:var(--surface)}}
.chip.on{{background:var(--text);color:var(--bg);border-color:var(--text)}}
.head{{display:flex;justify-content:space-between;align-items:baseline;padding:32px 48px 16px}}.head h2{{font-size:26px;font-family:{t.font_head}}}
.grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:24px;padding:0 48px 48px}}
.p .img{{position:relative;aspect-ratio:4/5;border-radius:var(--r);overflow:hidden;display:flex;align-items:center;justify-content:center}}
.tag{{position:absolute;top:12px;left:12px;background:var(--surface);font-size:11px;font-weight:700;padding:4px 10px;border-radius:999px}}
.p h3{{font-size:15px;margin-top:12px;font-weight:600}}.p .pr{{color:var(--muted);margin-top:4px;font-size:14px}}
@media (max-width:700px){{nav{{padding:14px 18px}}.nl{{display:none}}.hero{{grid-template-columns:1fr;margin:16px}}.hero .copy{{padding:28px}}
.hero h1{{font-size:34px}}.hero .vis{{display:none}}.chips{{padding:0 16px;overflow:hidden;flex-wrap:nowrap}}.head{{padding:24px 16px 12px}}
.grid{{grid-template-columns:repeat(2,1fr);gap:14px;padding:0 16px 32px}}}}
"""
    grid = "".join(
        f'<div class="p"><div class="img" style="background:{c[0]}">{"<span class=tag>New</span>" if new else ""}'
        f'<svg width="60%" viewBox="0 0 100 100"><rect x="18" y="20" width="64" height="66" rx="10" fill="{c[1]}"/><circle cx="50" cy="20" r="12" fill="none" stroke="{c[1]}" stroke-width="5"/></svg></div>'
        f'<h3>{escape(n)}</h3><div class="pr">${p}.00</div></div>'
        for n, p, new, c in prods)
    body = f"""<div class="bar">FREE SHIPPING ON ORDERS OVER $150 · 30-DAY RETURNS</div>
<nav><div class="logo">{name.lower()}</div><div class="nl">{''.join(f'<span>{c}</span>' for c in cats[:4])}</div>
<div class="icons">{C.icon('search', 20)}{C.icon('heart', 20, 'none') if False else C.icon('user', 20)}{C.icon('cart', 20)}<span class="cartc">{rng.randint(1, 4)}</span></div></nav>
<section class="hero"><div class="copy"><h1>The {rng.choice(['autumn', 'winter', 'spring', 'summer'])} edit, made to last.</h1>
<p>Natural fibres, considered details and pieces you will reach for every day.</p><button>Shop the collection</button></div>
<div class="vis">{C.art(rng, 640, 380, [t.brand_soft, t.brand, t.accent, t.warning])}</div></section>
<div class="chips">{''.join(f'<span class="chip{" on" if i == 0 else ""}">{c}</span>' for i, c in enumerate(cats))}</div>
<div class="head"><h2>Bestsellers</h2><span style="font-size:14px;text-decoration:underline">View all</span></div><div class="grid">{grid}</div>"""
    return Built(f"{name} storefront", C.page(name, css, body, t), [DESKTOP, MOBILE],
                 _comps("announcement-bar", "navbar", "hero", "chips", "product-grid"), tags=["responsive", "e-commerce"])


# =============================================================== DASHBOARDS
def _sidebar(t: Tokens, name: str, items: list[tuple[str, str]], active: int = 0, width: int = 240) -> tuple[str, str]:
    css = f""".side{{width:{width}px;flex:none;background:var(--surface);border-right:1px solid var(--border);padding:22px 14px;display:flex;flex-direction:column;gap:4px}}
.brand{{display:flex;align-items:center;gap:10px;font-weight:800;font-size:17px;padding:0 10px 22px}}
.brand i{{width:26px;height:26px;border-radius:var(--rs);background:var(--brand);display:block}}
.nav{{display:flex;align-items:center;gap:12px;padding:10px 12px;border-radius:var(--rs);color:var(--muted);font-size:14px;font-weight:500}}
.nav.on{{background:var(--brand-soft);color:var(--brand);font-weight:700}}"""
    html = f'<aside class="side"><div class="brand"><i></i>{name}</div>' + "".join(
        f'<div class="nav{" on" if i == active else ""}">{C.icon(ic)}<span>{lab}</span></div>' for i, (ic, lab) in enumerate(items)) + "</aside>"
    return css, html


@template("dash_kpi", "dashboard", 2)
def dash_kpi(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng)
    name = C.brand_name(rng)
    scss, side = _sidebar(t, name, [("home", "Overview"), ("chart", "Reports"), ("user", "Customers"), ("card", "Billing"), ("settings", "Settings")])
    kpis = [("Revenue", C.money(rng.uniform(40, 900) * 1000)), ("Active users", f"{rng.randint(2, 90):,}.{rng.randint(1, 9)}k"),
            ("Conversion", f"{rng.uniform(1.2, 6.8):.1f}%"), ("Churn", f"{rng.uniform(0.6, 3.9):.1f}%")]
    cards = ""
    for i, (lab, val) in enumerate(kpis):
        up = rng.random() < 0.7
        delta = f"{'+' if up else '-'}{rng.uniform(0.5, 18):.1f}%"
        cards += f"""<div class="kpi"><div class="kl">{lab}</div><div class="kv">{val}</div>
<div class="kd" style="color:var(--{'success' if up else 'danger'})">{delta} <span>vs last month</span></div>
<div class="spark">{C.line_chart(C.series(rng, 14, 40, 6, 0.8 if up else -0.8), 220, 46, t.brand if i % 2 == 0 else t.accent, fill=True)}</div></div>"""
    rows = ""
    for _ in range(4 + d):
        st = rng.choice([("Paid", "success"), ("Pending", "warning"), ("Failed", "danger")])
        pn = C.person(rng)
        rows += f"""<tr><td><div style="display:flex;gap:10px;align-items:center">{C.avatar(pn, hsl(rng.randint(0, 360), 55, 55), 28)}{pn}</div></td>
<td>#{rng.randint(10000, 99999)}</td><td>{rng.choice(['Pro plan', 'Team plan', 'Add-on seats', 'Starter plan'])}</td>
<td class="mono">{C.money(rng.uniform(20, 2400))}</td><td><span class="st {st[1]}">{st[0]}</span></td></tr>"""
    css = f"""body{{background:var(--bg);color:var(--text);font-family:{t.font_body};font-size:14px;display:flex;min-height:100vh}}{scss}
main{{flex:1;padding:28px 36px}}.top{{display:flex;justify-content:space-between;align-items:center}}
h1{{font-size:26px;font-weight:{t.head_weight};font-family:{t.font_head}}}.top p{{color:var(--muted);margin-top:4px}}
.search{{display:flex;align-items:center;gap:8px;background:var(--surface);border:1px solid var(--border);border-radius:var(--rs);padding:9px 14px;width:280px;color:var(--muted)}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:18px;margin-top:26px}}
.kpi{{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:18px 18px 10px;box-shadow:var(--shadow)}}
.kl{{color:var(--muted);font-size:13px}}.kv{{font-size:28px;font-weight:800;margin-top:6px;font-family:{t.font_mono}}}.kd{{font-size:12px;font-weight:700;margin-top:6px}}.kd span{{color:var(--muted);font-weight:400}}
.spark{{margin-top:10px}}
.panel{{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);margin-top:22px;box-shadow:var(--shadow)}}
.ph{{display:flex;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border);font-weight:700;font-size:16px}}
table{{width:100%;border-collapse:collapse}}th{{text-align:left;font-size:12px;color:var(--muted);font-weight:600;padding:12px 20px;text-transform:uppercase;letter-spacing:.5px}}
td{{padding:12px 20px;border-top:1px solid var(--border)}}.mono{{font-family:{t.font_mono}}}
.st{{padding:4px 10px;border-radius:999px;font-size:12px;font-weight:700}}.success{{color:var(--success);background:color-mix(in srgb,var(--success) 14%,transparent)}}
.warning{{color:var(--warning);background:color-mix(in srgb,var(--warning) 14%,transparent)}}.danger{{color:var(--danger);background:color-mix(in srgb,var(--danger) 14%,transparent)}}"""
    body = f"""{side}<main><div class="top"><div><h1>Good morning, {rng.choice(C.FIRST)}</h1><p>Here is what happened across {name} this month.</p></div>
<div class="search">{C.icon('search', 16)}Search…</div></div><div class="kpis">{cards}</div>
<div class="panel"><div class="ph">Recent transactions<span style="color:var(--brand);font-size:13px">View all</span></div>
<table><thead><tr><th>Customer</th><th>Invoice</th><th>Plan</th><th>Amount</th><th>Status</th></tr></thead><tbody>{rows}</tbody></table></div></main>"""
    return Built(f"{name} KPI overview", C.page(name, css, body, t), [DESKTOP], _comps("sidebar", "kpi-card", "sparkline", "data-table", "status-badge"))


@template("dash_analytics", "dashboard", 3)
def dash_analytics(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng)
    name = C.brand_name(rng)
    scss, side = _sidebar(t, name, [("grid", "Dashboard"), ("chart", "Analytics"), ("user", "Audience"), ("bolt", "Campaigns"), ("file", "Exports"), ("settings", "Settings")], 1, 220)
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    a = C.series(rng, 12, 60, 9, 2)
    b = C.series(rng, 12, 40, 7, 1)
    bars = [rng.randint(20, 100) for _ in range(7)]
    parts = [rng.randint(15, 45) for _ in range(4)]
    srcs = ["Organic search", "Direct", "Referral", "Social"]
    tops = "".join(f'<div class="tr"><span>/{rng.choice(["pricing", "blog/launch", "docs/api", "signup", "changelog", "customers"])}</span><b class="mono">{rng.randint(800, 24000):,}</b><div class="bar"><i style="width:{w}%"></i></div></div>'
                   for w in sorted([rng.randint(20, 100) for _ in range(3 + d)], reverse=True))
    css = f"""body{{background:var(--bg);color:var(--text);font-family:{t.font_body};font-size:14px;display:flex}}{scss}
main{{flex:1;padding:26px 32px}}h1{{font-size:24px;font-family:{t.font_head};font-weight:{t.head_weight}}}
.hdr{{display:flex;justify-content:space-between;align-items:center}}.range{{display:flex;gap:4px;background:var(--surface);border:1px solid var(--border);padding:4px;border-radius:var(--rs)}}
.range span{{padding:6px 12px;border-radius:var(--rs);font-size:13px;color:var(--muted)}}.range .on{{background:var(--brand);color:var(--on-brand)}}
.g{{display:grid;grid-template-columns:2fr 1fr;gap:20px;margin-top:22px}}.c{{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:20px;box-shadow:var(--shadow)}}
.ct{{display:flex;justify-content:space-between;font-weight:700;margin-bottom:14px}}.ct small{{color:var(--muted);font-weight:400}}
.legend{{display:flex;gap:16px;font-size:12px;color:var(--muted)}}.legend i{{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px}}
.big{{font-size:32px;font-weight:800;font-family:{t.font_mono}}}.months{{display:flex;justify-content:space-between;color:var(--muted);font-size:11px;margin-top:6px}}
.dl{{display:grid;gap:10px;margin-top:16px}}.dl div{{display:flex;justify-content:space-between;font-size:13px}}
.tr{{display:grid;grid-template-columns:1fr auto;gap:6px 12px;padding:8px 0}}.tr .bar{{grid-column:1/3;height:6px;background:var(--surface2);border-radius:3px}}
.tr .bar i{{display:block;height:100%;background:var(--brand);border-radius:3px}}.mono{{font-family:{t.font_mono}}}"""
    legend = "".join(f'<div><span><i style="background:{c}"></i>{s}</span><b class="mono">{p}%</b></div>' for s, p, c in zip(srcs, [round(100 * p / sum(parts)) for p in parts], t.chart_colors()))
    body = f"""{side}<main><div class="hdr"><h1>Analytics</h1><div class="range"><span>24h</span><span>7d</span><span class="on">12m</span><span>Custom</span></div></div>
<div class="g"><div class="c"><div class="ct"><div>Sessions<div class="big">{int(sum(a) * 1000):,}</div></div>
<div class="legend"><span><i style="background:{t.brand}"></i>This year</span><span><i style="background:{t.accent}"></i>Last year</span></div></div>
{C.line_chart(a, 760, 230, t.brand, grid=t.border, extra=[(b, t.accent)])}<div class="months">{''.join(f'<span>{m}</span>' for m in months)}</div></div>
<div class="c"><div class="ct">Traffic sources</div><div style="display:flex;justify-content:center">{C.donut(parts, t.chart_colors(), 170, 22, t.surface2, f'{sum(parts) * 1.3:.0f}k', t.text, 'visitors', t.muted)}</div><div class="dl">{legend}</div></div>
<div class="c"><div class="ct">Signups by weekday<small>last 30 days</small></div>{C.bar_chart(bars, 760, 200, t.brand_soft if not t.dark else t.surface2, labels=['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'], label_color=t.muted, highlight=bars.index(max(bars)), hl_color=t.brand, radius=t.radius_sm)}</div>
<div class="c"><div class="ct">Top pages</div>{tops}</div></div></main>"""
    return Built(f"{name} analytics", C.page(name, css, body, t), [DESKTOP], _comps("sidebar", "segmented-control", "line-chart", "donut-chart", "bar-chart", "ranked-bars"))


@template("dash_infra", "dashboard", 4)
def dash_infra(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng, dark=True)
    name = C.brand_name(rng)
    svcs = C.sample(rng, C.SERVICES, 8)
    tiles = ""
    for s in svcs:
        st = rng.choices(["ok", "warn", "down"], [8, 2, 1])[0]
        col = {"ok": t.success, "warn": t.warning, "down": t.danger}[st]
        tiles += f"""<div class="svc"><div class="sh"><span class="dot" style="background:{col}"></span><b>{s}</b><span class="rg">{rng.choice(['eu-west-1', 'us-east-2', 'ap-south-1'])}</span></div>
<div class="sm"><div><small>p95</small><span>{rng.randint(12, 480)}ms</span></div><div><small>rps</small><span>{rng.randint(40, 9000):,}</span></div><div><small>err</small><span style="color:{col}">{rng.uniform(0, 4.5 if st != 'ok' else 0.4):.2f}%</span></div></div>
{C.line_chart(C.series(rng, 30, 50, 10, 0), 300, 40, col, fill=True, stroke=1.5)}</div>"""
    heat = "".join(f'<i style="background:{t.brand};opacity:{rng.choice([0.08, 0.2, 0.35, 0.55, 0.8, 1])}"></i>' for _ in range(24 * 7))
    logs = ""
    for _ in range(6 + d):
        lv = rng.choices(["INFO", "WARN", "ERROR"], [6, 2, 1])[0]
        col = {"INFO": t.muted, "WARN": t.warning, "ERROR": t.danger}[lv]
        logs += f'<div><span class="ts">{rng.randint(10, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}.{rng.randint(0, 999):03d}</span> <span style="color:{col}">{lv:5}</span> <span class="svcn">{rng.choice(svcs)}</span> {rng.choice(["request completed", "cache miss for key", "retrying upstream call", "connection pool saturated", "job finished", "health check passed", "slow query detected"])} <span class="ts">id={rng.randint(100000, 999999)}</span></div>'
    css = f"""body{{background:var(--bg);color:var(--text);font-family:{t.font_body};font-size:13px;padding:20px 24px}}
.top{{display:flex;align-items:center;justify-content:space-between;margin-bottom:18px}}.top h1{{font-size:20px;display:flex;align-items:center;gap:10px}}
.live{{font-size:11px;background:color-mix(in srgb,var(--success) 18%,transparent);color:var(--success);padding:3px 8px;border-radius:999px;font-weight:700}}
.filters{{display:flex;gap:8px}}.filters span{{border:1px solid var(--border);padding:6px 12px;border-radius:var(--rs);color:var(--muted)}}
.grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}.svc{{background:var(--surface);border:1px solid var(--border);border-radius:var(--rs);padding:12px}}
.sh{{display:flex;align-items:center;gap:8px;font-family:{t.font_mono}}}.dot{{width:8px;height:8px;border-radius:50%}}.rg{{margin-left:auto;color:var(--muted);font-size:11px}}
.sm{{display:flex;gap:16px;margin:10px 0 6px;font-family:{t.font_mono}}}.sm small{{display:block;color:var(--muted);font-size:10px;text-transform:uppercase}}
.row{{display:grid;grid-template-columns:1.2fr 1fr;gap:12px;margin-top:12px}}.panel{{background:var(--surface);border:1px solid var(--border);border-radius:var(--rs);padding:14px}}
.pt{{font-weight:700;margin-bottom:10px;display:flex;justify-content:space-between}}.pt small{{color:var(--muted);font-weight:400}}
.heat{{display:grid;grid-template-columns:repeat(24,1fr);gap:3px}}.heat i{{aspect-ratio:1;border-radius:2px;display:block}}
.logs{{font-family:{t.font_mono};font-size:12px;line-height:1.75;white-space:nowrap;overflow:hidden}}.ts{{color:var(--muted)}}.svcn{{color:var(--accent)}}"""
    body = f"""<div class="top"><h1>{C.icon('terminal', 20, t.brand)} {name} / production <span class="live">● LIVE</span></h1>
<div class="filters"><span>Last 1h</span><span>All regions</span><span>Auto-refresh 10s</span></div></div>
<div class="grid">{tiles}</div><div class="row"><div class="panel"><div class="pt">Request volume by hour<small>7 days</small></div><div class="heat">{heat}</div></div>
<div class="panel"><div class="pt">Live log stream<small>tail -f</small></div><div class="logs">{logs}</div></div></div>"""
    return Built(f"{name} infra monitor", C.page(name, css, body, t), [DESKTOP], _comps("status-tile", "sparkline", "heatmap", "log-stream"), tags=["dark"])


@template("dash_finance", "dashboard", 5)
def dash_finance(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng)
    name = C.brand_name(rng)
    scss, side = _sidebar(t, name, [("home", "Home"), ("wallet", "Portfolio"), ("chart", "Markets"), ("clock", "History"), ("shield", "Security")], 1, 220)
    total = rng.uniform(80, 900) * 1000
    hold = []
    for tk in C.sample(rng, C.TICKERS, 6):
        hold.append((tk, rng.randint(5, 400), rng.uniform(12, 480), rng.uniform(-6, 9)))
    hrows = "".join(f'<tr><td><b>{tk}</b></td><td class="m">{q}</td><td class="m">{C.money(p)}</td><td class="m">{C.money(q * p)}</td><td class="m" style="color:var(--{"success" if c >= 0 else "danger"})">{c:+.2f}%</td><td>{C.line_chart(C.series(rng, 16, 50, 6, c / 4), 110, 28, t.success if c >= 0 else t.danger, fill=False, stroke=1.6)}</td></tr>' for tk, q, p, c in hold)
    acts = "".join(f'<div class="act"><span class="ai">{C.icon(rng.choice(["arrow", "plus", "card"]), 16)}</span><div><b>{rng.choice(["Bought", "Sold", "Dividend", "Deposit"])} {rng.choice(C.TICKERS)}</b><small>{rng.randint(1, 28)} Nov · {rng.randint(9, 17)}:{rng.randint(10, 59)}</small></div><span class="m">{C.money(rng.uniform(50, 9000))}</span></div>' for _ in range(5))
    alloc = [rng.randint(10, 40) for _ in range(4)]
    perf = C.series(rng, 40, 100, 5, 1.1)
    css = f"""body{{background:var(--bg);color:var(--text);font-family:{t.font_body};font-size:14px;display:flex}}{scss}
main{{flex:1;padding:26px 30px;display:grid;grid-template-columns:1fr 320px;gap:20px;align-content:start}}
.c{{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:20px;box-shadow:var(--shadow)}}
.m{{font-family:{t.font_mono}}}.lbl{{color:var(--muted);font-size:13px}}.tot{{font-size:40px;font-weight:800;margin:6px 0}}
.chg{{color:var(--success);font-weight:700}}.tabs{{display:flex;gap:6px;border-bottom:1px solid var(--border);margin:18px 0 16px}}
.tabs button{{padding:10px 14px;color:var(--muted);font-weight:600;border-bottom:2px solid transparent;margin-bottom:-1px}}
.tabs button.on{{color:var(--brand);border-color:var(--brand)}}.pane{{display:none}}.pane.on{{display:block}}
table{{width:100%;border-collapse:collapse}}th{{text-align:left;color:var(--muted);font-size:12px;font-weight:600;padding:8px 6px}}td{{padding:10px 6px;border-top:1px solid var(--border)}}
.act{{display:flex;align-items:center;gap:12px;padding:10px 0;border-top:1px solid var(--border)}}.act small{{display:block;color:var(--muted);font-size:12px}}.act .m{{margin-left:auto}}
.ai{{width:32px;height:32px;border-radius:50%;background:var(--brand-soft);color:var(--brand);display:flex;align-items:center;justify-content:center}}
.leg div{{display:flex;justify-content:space-between;padding:6px 0;font-size:13px}}.leg i{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:8px}}
.wl div{{display:flex;justify-content:space-between;padding:10px 0;border-top:1px solid var(--border)}}
.btn{{display:block;width:100%;padding:12px;background:var(--brand);color:var(--on-brand);border-radius:var(--rs);font-weight:700;margin-top:14px}}"""
    alloc_names = ["Equities", "Bonds", "Crypto", "Cash"]
    leg = "".join(f'<div><span><i style="background:{c}"></i>{n}</span><b class="m">{round(100 * a / sum(alloc))}%</b></div>' for n, a, c in zip(alloc_names, alloc, t.chart_colors()))
    wl = "".join(f'<div><b>{tk}</b><span class="m" style="color:var(--{"success" if ch > 0 else "danger"})">{ch:+.2f}%</span></div>' for tk, ch in [(x, rng.uniform(-5, 5)) for x in C.sample(rng, C.TICKERS, 4)])
    body = f"""{side}<main><div class="c"><div class="lbl">Total portfolio value</div><div class="tot m">{C.money(total)}</div>
<span class="chg">+{C.money(total * 0.034)} (3.40%)</span> <span class="lbl">past 30 days</span>
<div class="tabs"><button class="on" data-t="ov">Overview</button><button data-t="ho">Holdings</button><button data-t="ac">Activity</button></div>
<div class="pane on" id="ov">{C.line_chart(perf, 820, 250, t.brand, grid=t.border)}</div>
<div class="pane" id="ho"><table><thead><tr><th>Asset</th><th>Qty</th><th>Price</th><th>Value</th><th>24h</th><th>Trend</th></tr></thead><tbody>{hrows}</tbody></table></div>
<div class="pane" id="ac">{acts}</div></div>
<div style="display:grid;gap:20px;align-content:start"><div class="c"><b>Allocation</b><div style="display:flex;justify-content:center;margin:12px 0">{C.donut(alloc, t.chart_colors(), 150, 20, t.surface2)}</div><div class="leg">{leg}</div></div>
<div class="c wl"><b>Watchlist</b>{wl}<button class="btn">Trade</button></div></div></main>"""
    js = """document.querySelectorAll('.tabs button').forEach(b=>b.onclick=()=>{document.querySelectorAll('.tabs button').forEach(x=>x.classList.toggle('on',x===b));document.querySelectorAll('.pane').forEach(p=>p.classList.toggle('on',p.id===b.dataset.t));});"""
    tk0 = hold[0][0]
    tests = [
        FunctionalTest(name="holdings tab shows holdings table", steps=[_click("Holdings")],
                       expect=[TestExpectation(type="text_visible", text=tk0), TestExpectation(type="text_visible", text="Qty")]),
        FunctionalTest(name="activity tab shows activity feed", steps=[_click("Activity")],
                       expect=[TestExpectation(type="text_hidden", text="Qty")]),
        FunctionalTest(name="overview hides holdings table", steps=[_click("Holdings"), _click("Overview")],
                       expect=[TestExpectation(type="text_hidden", text="Qty")]),
    ]
    states = [ChallengeState(name="holdings", description="After clicking the 'Holdings' tab.", steps=[_click("Holdings")]),
              ChallengeState(name="activity", description="After clicking the 'Activity' tab.", steps=[_click("Activity")])]
    return Built(f"{name} portfolio", C.page(name, css, body, t, js), [DESKTOP],
                 _comps("sidebar", "tabs", "line-chart", "data-table", "donut-chart", "watchlist", "activity-feed"), tests, states,
                 "The Overview / Holdings / Activity tabs switch the main panel between a performance chart, a holdings table (columns Asset, Qty, Price, Value, 24h, Trend) and a recent-activity list. Only one panel is visible at a time and the active tab is highlighted.",
                 ["interactive"])


# =============================================================== MOBILE
_PHONE = """body{{background:var(--bg);color:var(--text);font-family:{font};font-size:15px;width:390px;min-height:844px;position:relative;overflow:hidden}}
.status{{display:flex;justify-content:space-between;padding:14px 26px 0;font-weight:700;font-size:14px}}
.status .r{{display:flex;gap:6px;align-items:center}}.status .r i{{display:block;background:var(--text);border-radius:2px}}"""


def _status(time: str) -> str:
    return f'<div class="status"><span>{time}</span><span class="r"><i style="width:16px;height:10px"></i><i style="width:14px;height:10px;opacity:.7"></i><i style="width:24px;height:11px;border-radius:3px"></i></span></div>'


@template("mobile_music", "mobile", 1)
def mobile_music(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng, dark=True)
    song = f"{rng.choice(C.SONG_A)} {rng.choice(C.SONG_B)}"
    artist = C.person(rng)
    dur = rng.randint(150, 300)
    pos = rng.randint(20, dur - 20)
    css = _PHONE.format(font=t.font_body) + f"""
.hdr{{display:flex;justify-content:space-between;align-items:center;padding:22px 26px;color:var(--muted);font-size:13px;font-weight:600;letter-spacing:1px;text-transform:uppercase}}
.cover{{margin:12px 26px 0;border-radius:var(--r);overflow:hidden;box-shadow:0 20px 50px rgba(0,0,0,.45)}}
.meta{{display:flex;justify-content:space-between;align-items:center;padding:30px 26px 0}}h1{{font-size:24px;font-weight:800}}.meta p{{color:var(--muted);margin-top:4px}}
.prog{{margin:28px 26px 0;height:5px;background:var(--surface2);border-radius:3px}}.prog i{{display:block;height:100%;width:{100 * pos / dur:.1f}%;background:var(--brand);border-radius:3px}}
.times{{display:flex;justify-content:space-between;padding:8px 26px;color:var(--muted);font-size:12px;font-family:{t.font_mono}}}
.ctrl{{display:flex;justify-content:center;align-items:center;gap:44px;margin-top:22px}}
.play{{width:76px;height:76px;border-radius:50%;background:var(--brand);color:var(--on-brand);display:flex;align-items:center;justify-content:center}}
.play .pa{{display:none}}body.playing .play .pa{{display:block}}body.playing .play .pl{{display:none}}
.state{{text-align:center;color:var(--muted);font-size:13px;margin-top:22px}}"""
    body = f"""{_status('9:41')}<div class="hdr">{C.icon('prev', 18, 'none' if False else t.muted)}<span>Now playing</span>{C.icon('grid', 18, t.muted)}</div>
<div class="cover">{C.art(rng, 338, 338, [t.brand_soft, t.brand, t.accent, t.warning])}</div>
<div class="meta"><div><h1>{song}</h1><p>{artist}</p></div>{C.icon('heart', 24, t.brand)}</div>
<div class="prog"><i></i></div><div class="times"><span>{pos // 60}:{pos % 60:02d}</span><span>{dur // 60}:{dur % 60:02d}</span></div>
<div class="ctrl">{C.icon('prev', 28, t.text)}<button class="play" aria-label="Play">{C.icon('play', 30, t.on_brand).replace('<svg', '<svg class="pl"')}{C.icon('pause', 30, t.on_brand).replace('<svg', '<svg class="pa"')}</button>{C.icon('next', 28, t.text)}</div>
<div class="state" id="st">Paused</div>"""
    js = """const p=document.querySelector('.play'),s=document.getElementById('st');p.onclick=()=>{const on=document.body.classList.toggle('playing');s.textContent=on?'Playing':'Paused';p.setAttribute('aria-label',on?'Pause':'Play')};"""
    tests = [FunctionalTest(name="play button toggles playback state", steps=[TestStep(action="click", role="button", text="Play")],
                            expect=[TestExpectation(type="text_visible", text="Playing")])]
    states = [ChallengeState(name="playing", description="After pressing the round play button.", steps=[TestStep(action="click", role="button", text="Play")])]
    return Built(f"Player — {song}", C.page(song, css, body, t, js), [MOBILE], _comps("status-bar", "album-art", "progress", "media-controls"), tests, states,
                 "Pressing the round Play button (accessible name 'Play') switches it to a pause icon, changes the status text under the controls from 'Paused' to 'Playing', and the button's accessible name becomes 'Pause'.",
                 ["interactive"])


@template("mobile_banking", "mobile", 2)
def mobile_banking(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng)
    bank = C.brand_name(rng)
    user = rng.choice(C.FIRST)
    bal = rng.uniform(1200, 48000)
    acts = [("send", "Send"), ("plus", "Top up"), ("card", "Cards"), ("grid", "More")]
    tx = ""
    for _ in range(3 + d):
        neg = rng.random() < 0.7
        what = rng.choice(["Coffee Lab", "Metro Transit", "Salary", "Grocer & Co", "Streamly", "Refund", "Bookshop", "Gym Pass"])
        tx += f'<div class="tx"><div class="ti" style="background:{hsl(rng.randint(0, 360), 60, 92 if not t.dark else 20)}">{C.icon(rng.choice(["card", "cart", "bolt", "heart"]), 18, hsl(rng.randint(0, 360), 50, 45))}</div><div><b>{what}</b><small>{rng.choice(["Today", "Yesterday", "Mon"])}, {rng.randint(8, 21)}:{rng.randint(10, 59)}</small></div><span class="amt{" pos" if not neg else ""}">{"-" if neg else "+"}{C.money(rng.uniform(3, 900 if neg else 3200))}</span></div>'
    css = _PHONE.format(font=t.font_body) + f"""
.hi{{display:flex;align-items:center;justify-content:space-between;padding:20px 22px}}.hi small{{color:var(--muted);display:block}}.hi b{{font-size:20px}}
.card{{margin:6px 22px;padding:22px;border-radius:calc(var(--r) + 6px);background:var(--brand);color:var(--on-brand);position:relative;overflow:hidden}}
.card::after{{content:"";position:absolute;width:220px;height:220px;border-radius:50%;background:rgba(255,255,255,.12);right:-70px;top:-90px}}
.card small{{opacity:.8}}.card .bal{{font-size:34px;font-weight:800;margin:6px 0 18px;font-family:{t.font_mono}}}.card .row{{display:flex;justify-content:space-between;font-size:13px;opacity:.9}}
.acts{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;padding:22px}}.act{{text-align:center;font-size:12px;font-weight:600}}
.act div{{width:56px;height:56px;margin:0 auto 8px;border-radius:var(--r);background:var(--surface);border:1px solid var(--border);display:flex;align-items:center;justify-content:center;color:var(--brand)}}
.sec{{display:flex;justify-content:space-between;padding:4px 22px 8px;font-weight:700}}.sec span{{color:var(--brand);font-size:13px}}
.tx{{display:flex;align-items:center;gap:12px;padding:11px 22px}}.ti{{width:42px;height:42px;border-radius:12px;display:flex;align-items:center;justify-content:center}}
.tx small{{display:block;color:var(--muted);font-size:12px;margin-top:2px}}.amt{{margin-left:auto;font-weight:700;font-family:{t.font_mono}}}.pos{{color:var(--success)}}
.tabbar{{position:absolute;bottom:0;left:0;right:0;height:84px;background:var(--surface);border-top:1px solid var(--border);display:flex;justify-content:space-around;padding-top:14px;color:var(--muted);font-size:11px}}
.tabbar div{{display:flex;flex-direction:column;align-items:center;gap:4px}}.tabbar .on{{color:var(--brand)}}"""
    body = f"""{_status('9:41')}<div class="hi"><div><small>Welcome back</small><b>{user}</b></div>{C.avatar(user + ' ' + bank, t.accent, 40)}</div>
<div class="card"><small>Total balance</small><div class="bal">{C.money(bal)}</div><div class="row"><span>•••• {rng.randint(1000, 9999)}</span><span>{bank}</span></div></div>
<div class="acts">{''.join(f'<div class="act"><div>{C.icon(i, 22)}</div>{l}</div>' for i, l in acts)}</div>
<div class="sec">Recent activity<span>See all</span></div>{tx}
<div class="tabbar">{''.join(f'<div class="{"on" if j == 0 else ""}">{C.icon(i, 22)}<span>{l}</span></div>' for j, (i, l) in enumerate([("home", "Home"), ("chart", "Insights"), ("card", "Cards"), ("user", "Profile")]))}</div>"""
    return Built(f"{bank} banking", C.page(bank, css, body, t), [MOBILE], _comps("status-bar", "balance-card", "action-grid", "transaction-list", "tab-bar"))


@template("mobile_fitness", "mobile", 3)
def mobile_fitness(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng, dark=rng.random() < 0.6)
    rings = [(rng.uniform(0.35, 0.95), t.danger, "Move", f"{rng.randint(200, 700)}/{rng.choice([500, 600, 750])} kcal"),
             (rng.uniform(0.3, 0.95), t.success, "Exercise", f"{rng.randint(10, 55)}/60 min"),
             (rng.uniform(0.3, 0.95), t.brand, "Stand", f"{rng.randint(4, 12)}/12 h")]
    rsvg = '<div style="position:relative;width:190px;height:190px">' + "".join(
        f'<div style="position:absolute;inset:{i * 26}px">{C.ring(p, c, 190 - i * 52, 20, t.surface2)}</div>' for i, (p, c, _, _) in enumerate(rings)) + "</div>"
    week = [rng.randint(2000, 14000) for _ in range(7)]
    workouts = "".join(f'<div class="w"><div class="wi" style="background:{c}">{C.icon(ic, 20, "#fff")}</div><div><b>{n}</b><small>{rng.randint(20, 75)} min · {rng.randint(150, 640)} kcal</small></div><span>{rng.choice(["Today", "Yesterday", "Tue", "Mon"])}</span></div>'
                       for n, ic, c in C.sample(rng, [("Outdoor run", "bolt", t.danger), ("Cycling", "clock", t.brand), ("Strength", "flame", t.warning), ("Yoga", "heart", t.success), ("Swim", "star", t.accent)], 2 + min(d, 3)))
    css = _PHONE.format(font=t.font_body) + f"""
h1{{font-size:30px;font-weight:800;padding:18px 22px 4px;font-family:{t.font_head}}}.date{{color:var(--muted);padding:0 22px;font-size:13px;text-transform:uppercase;letter-spacing:1px}}
.rings{{display:flex;align-items:center;gap:18px;margin:18px 22px;padding:18px;background:var(--surface);border-radius:var(--r);border:1px solid var(--border)}}
.rl div{{margin-bottom:10px}}.rl small{{display:block;color:var(--muted);font-size:12px}}.rl b{{font-family:{t.font_mono};font-size:14px}}
.stats{{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;padding:0 22px}}.st{{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:12px}}
.st small{{color:var(--muted);font-size:11px}}.st b{{display:block;font-size:19px;margin-top:4px;font-family:{t.font_mono}}}
.box{{margin:14px 22px;background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:16px}}.bt{{display:flex;justify-content:space-between;font-weight:700;margin-bottom:10px}}.bt small{{color:var(--muted);font-weight:400}}
.w{{display:flex;align-items:center;gap:12px;padding:10px 22px}}.wi{{width:42px;height:42px;border-radius:12px;display:flex;align-items:center;justify-content:center}}.w small{{display:block;color:var(--muted);font-size:12px}}.w span{{margin-left:auto;color:var(--muted);font-size:12px}}"""
    body = f"""{_status('7:12')}<div class="date">{rng.choice(['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'])}, {rng.randint(1, 28)} {rng.choice(['March', 'June', 'October'])}</div><h1>Summary</h1>
<div class="rings">{rsvg}<div class="rl">{''.join(f'<div><small>{n}</small><b style="color:{c}">{v}</b></div>' for _, c, n, v in rings)}</div></div>
<div class="stats"><div class="st"><small>Steps</small><b>{rng.randint(3000, 15000):,}</b></div><div class="st"><small>Distance</small><b>{rng.uniform(2, 12):.1f} km</b></div><div class="st"><small>Heart</small><b>{rng.randint(58, 82)} bpm</b></div></div>
<div class="box"><div class="bt">Steps this week<small>avg {sum(week) // 7:,}</small></div>{C.bar_chart(week, 306, 120, t.brand, labels=list('MTWTFSS'), label_color=t.muted, radius=4)}</div>
<div class="bt" style="padding:4px 22px;font-weight:700">Workouts</div>{workouts}"""
    return Built("Fitness summary", C.page("Fitness", css, body, t), [MOBILE], _comps("status-bar", "activity-rings", "stat-grid", "bar-chart", "list"))


@template("mobile_messaging", "mobile", 4)
def mobile_messaging(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng)
    other = C.person(rng)
    lines = [
        ("in", f"Hey! Are we still on for {rng.choice(['Friday', 'tomorrow', 'the weekend'])}?"),
        ("out", "Yes! I booked the table for 7:30 🙌"),
        ("in", f"Perfect. Should I bring the {rng.choice(['slides', 'tickets', 'camera', 'map'])}?"),
        ("out", "Please do — and the charger, mine died again"),
        ("in", "Ha, classic. See you there!"),
        ("out", f"Running {rng.randint(5, 15)} min late, sorry!"),
    ][: 4 + min(d, 2)]
    bub = ""
    for i, (side, txt) in enumerate(lines):
        if i == 2:
            bub += '<div class="day">Today</div>'
        bub += f'<div class="m {side}"><div class="b">{escape(txt)}<span class="tm">{rng.randint(9, 11)}:{rng.randint(10, 59)}</span></div></div>'
    css = _PHONE.format(font=t.font_body) + f"""
.hd{{display:flex;align-items:center;gap:12px;padding:16px 18px;border-bottom:1px solid var(--border);background:var(--surface)}}.hd small{{display:block;color:var(--success);font-size:12px}}.hd .ic{{margin-left:auto;display:flex;gap:18px;color:var(--brand)}}
.thread{{padding:16px 14px;display:flex;flex-direction:column;gap:8px}}.m{{display:flex}}.m.out{{justify-content:flex-end}}
.b{{max-width:76%;padding:10px 14px;border-radius:18px;line-height:1.4;font-size:15px;position:relative}}
.in .b{{background:var(--surface2);border-bottom-left-radius:4px}}.out .b{{background:var(--brand);color:var(--on-brand);border-bottom-right-radius:4px}}
.tm{{display:block;font-size:10px;opacity:.65;margin-top:4px;text-align:right}}.day{{align-self:center;font-size:11px;color:var(--muted);background:var(--surface2);padding:4px 10px;border-radius:999px;margin:6px 0}}
.typing{{display:flex;gap:4px;padding:12px 14px;background:var(--surface2);border-radius:18px;width:62px;margin-left:14px}}.typing i{{width:7px;height:7px;border-radius:50%;background:var(--muted);display:block}}
.comp{{position:absolute;left:0;right:0;bottom:0;padding:12px 14px 30px;background:var(--surface);border-top:1px solid var(--border);display:flex;gap:10px;align-items:center}}
.inp{{flex:1;background:var(--surface2);border-radius:999px;padding:11px 16px;color:var(--muted)}}.send{{width:42px;height:42px;border-radius:50%;background:var(--brand);display:flex;align-items:center;justify-content:center}}"""
    body = f"""{_status('10:24')}<div class="hd">{C.icon('prev', 18, t.brand)}{C.avatar(other, t.accent, 40)}<div><b>{other}</b><small>online</small></div><div class="ic">{C.icon('message', 20)}{C.icon('user', 20)}</div></div>
<div class="thread">{bub}</div><div class="typing"><i></i><i></i><i></i></div>
<div class="comp">{C.icon('plus', 24, t.brand)}<div class="inp">Message</div><div class="send">{C.icon('send', 18, t.on_brand)}</div></div>"""
    return Built(f"Chat with {other}", C.page("Messages", css, body, t), [MOBILE], _comps("status-bar", "chat-header", "message-bubbles", "typing-indicator", "composer"))


# =============================================================== DESKTOP
def _window(t: Tokens, title: str, inner: str, bar_bg: str = "var(--surface2)") -> str:
    return (f'<div class="win"><div class="tb" style="background:{bar_bg}"><span class="tl"><i style="background:#ff5f57"></i><i style="background:#febc2e"></i><i style="background:#28c840"></i></span>'
            f'<span class="tt">{escape(title)}</span></div>{inner}</div>')


_WIN_CSS = """.win{{position:absolute;inset:{inset};border-radius:12px;overflow:hidden;border:1px solid var(--border);background:var(--surface);box-shadow:0 30px 80px rgba(0,0,0,.35);display:flex;flex-direction:column}}
.tb{{height:38px;display:flex;align-items:center;position:relative;border-bottom:1px solid var(--border);flex:none}}.tl{{display:flex;gap:8px;padding-left:14px}}.tl i{{width:12px;height:12px;border-radius:50%;display:block}}
.tt{{position:absolute;left:0;right:0;text-align:center;font-size:13px;color:var(--muted);pointer-events:none}}"""


@template("desktop_terminal", "desktop", 2)
def desktop_terminal(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng, dark=True)
    user, host = rng.choice(["dev", "ana", "kai", "root"]), rng.choice(["forge", "atlas", "nimbus", "lab"])
    proj = C.brand_name(rng).lower()
    prompt = f'<span style="color:var(--success)">{user}@{host}</span>:<span style="color:var(--brand)">~/{proj}</span>$ '
    out = [
        prompt + "git status",
        f"On branch <span style='color:var(--accent)'>feature/{rng.choice(['search', 'billing', 'auth', 'export'])}</span>",
        "Changes not staged for commit:",
        f"  <span style='color:var(--danger)'>modified:   src/{rng.choice(['app', 'server', 'index'])}.ts</span>",
        f"  <span style='color:var(--danger)'>modified:   package.json</span>",
        "",
        prompt + "npm test",
    ]
    for _ in range(2 + d):
        ok = rng.random() < 0.8
        out.append(f" <span style='color:var(--{'success' if ok else 'danger'})'>{'✓' if ok else '✗'}</span> {rng.choice(['parses config', 'renders header', 'handles empty input', 'retries on 503', 'caches tokens', 'formats currency'])} <span style='color:var(--muted)'>({rng.randint(2, 90)} ms)</span>")
    out += ["", f" Tests: <span style='color:var(--success)'>{rng.randint(20, 60)} passed</span>, {rng.randint(0, 2)} failed", prompt + '<span class="cur"></span>']
    css = f"""body{{background:{hsl(t.hue, 30, 22)};font-family:{t.font_body};width:1280px;height:800px;position:relative;overflow:hidden}}
{_WIN_CSS.format(inset='70px 120px')}.tabs{{display:flex;background:var(--surface2);border-bottom:1px solid var(--border)}}
.tab{{padding:9px 18px;font-size:12px;color:var(--muted);border-right:1px solid var(--border);font-family:{t.font_mono}}}.tab.on{{background:var(--bg);color:var(--text)}}
pre{{flex:1;background:var(--bg);color:var(--text);font-family:{t.font_mono};font-size:15px;line-height:1.6;padding:16px 20px;overflow:hidden}}
.cur{{display:inline-block;width:9px;height:17px;background:var(--text);vertical-align:-3px}}"""
    inner = f'<div class="tabs"><div class="tab on">zsh — {proj}</div><div class="tab">node</div><div class="tab">ssh {host}</div></div><pre>' + "\n".join(out) + "</pre>"
    return Built("Terminal session", C.page("Terminal", css, _window(t, f"{user}@{host} — ~/{proj}", inner), t), [LAPTOP],
                 _comps("window-chrome", "tab-strip", "terminal-output"), tags=["dark", "monospace"])


@template("desktop_files", "desktop", 3)
def desktop_files(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng)
    files = C.sample(rng, C.FILES, 8 + min(d, 4))
    ext_col = {"pdf": t.danger, "zip": t.warning, "xlsx": t.success, "png": t.accent, "md": t.muted, "mp4": t.brand, "sql": t.accent, "svg": t.warning, "csv": t.success, "m4a": t.brand, "key": t.accent}
    tiles = "".join(f'<div class="f{" sel" if i == 1 else ""}"><div class="fi" style="color:{ext_col.get(f.split(".")[-1], t.muted)}">{C.icon("file", 44, "currentColor", 1.5)}<span>{f.split(".")[-1].upper()}</span></div><div class="fn">{f}</div></div>' for i, f in enumerate(files))
    tree = [("Favorites", None), ("Recents", "clock"), ("Desktop", "home"), ("Documents", "folder"), ("Downloads", "folder"), ("Projects", "folder"), ("Locations", None), ("Cloud Drive", "folder"), ("Shared", "user")]
    tr = "".join(f'<div class="sg">{n}</div>' if ic is None else f'<div class="si{" on" if n == "Documents" else ""}">{C.icon(ic, 16)}{n}</div>' for n, ic in tree)
    sel = files[1]
    css = f"""body{{background:{hsl(t.hue + 40, 35, 70 if not t.dark else 18)};font-family:{t.font_body};font-size:13px;color:var(--text);width:1440px;height:900px;position:relative;overflow:hidden}}
{_WIN_CSS.format(inset='60px 90px')}.body{{flex:1;display:flex;min-height:0}}
.side{{width:200px;background:var(--surface2);padding:12px 10px;border-right:1px solid var(--border)}}.sg{{font-size:11px;color:var(--muted);font-weight:700;padding:12px 8px 6px}}
.si{{display:flex;gap:8px;align-items:center;padding:6px 8px;border-radius:6px;color:var(--text)}}.si svg{{color:var(--brand)}}.si.on{{background:var(--brand-soft)}}
.main{{flex:1;display:flex;flex-direction:column}}.tool{{display:flex;align-items:center;gap:12px;padding:10px 16px;border-bottom:1px solid var(--border)}}
.crumb{{font-weight:700;font-size:15px}}.crumb span{{color:var(--muted);font-weight:400}}.seg{{margin-left:auto;display:flex;border:1px solid var(--border);border-radius:6px;overflow:hidden}}.seg span{{padding:5px 10px}}.seg .on{{background:var(--surface2)}}
.srch{{display:flex;gap:6px;align-items:center;border:1px solid var(--border);border-radius:6px;padding:5px 10px;color:var(--muted);width:200px}}
.grid{{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;padding:20px}}.f{{text-align:center;padding:10px 6px;border-radius:8px}}.f.sel{{background:var(--brand-soft)}}
.fi{{position:relative;display:flex;justify-content:center}}.fi span{{position:absolute;bottom:8px;font-size:9px;font-weight:800}}.fn{{margin-top:6px;word-break:break-all}}
.f.sel .fn{{background:var(--brand);color:var(--on-brand);border-radius:4px;padding:1px 4px;display:inline-block}}
.info{{width:250px;border-left:1px solid var(--border);padding:20px}}.prev{{height:150px;border-radius:8px;background:var(--surface2);display:flex;align-items:center;justify-content:center;color:{ext_col.get(sel.split('.')[-1], t.muted)}}}
.info h3{{font-size:15px;margin:14px 0 10px;word-break:break-all}}.kv{{display:flex;justify-content:space-between;padding:6px 0;border-top:1px solid var(--border)}}.kv span{{color:var(--muted)}}
.status{{padding:6px 16px;border-top:1px solid var(--border);color:var(--muted);font-size:12px}}"""
    inner = f"""<div class="body"><div class="side">{tr}</div><div class="main"><div class="tool">{C.icon('prev', 14)}{C.icon('next', 14)}<div class="crumb"><span>Documents ›</span> {rng.choice(['Q3 Planning', 'Client Work', 'Archive 2024', 'Launch'])}</div>
<div class="seg"><span class="on">{C.icon('grid', 14)}</span><span>{C.icon('file', 14)}</span></div><div class="srch">{C.icon('search', 14)}Search</div></div>
<div class="grid">{tiles}</div><div style="flex:1"></div><div class="status">{len(files)} items, {rng.randint(10, 400)} GB available</div></div>
<div class="info"><div class="prev">{C.icon('file', 70, 'currentColor', 1.2)}</div><h3>{sel}</h3>
<div class="kv"><span>Kind</span>{sel.split('.')[-1].upper()} file</div><div class="kv"><span>Size</span>{rng.uniform(0.2, 90):.1f} MB</div><div class="kv"><span>Modified</span>{rng.randint(1, 28)} Oct, {rng.randint(9, 18)}:{rng.randint(10, 59)}</div><div class="kv"><span>Owner</span>{C.person(rng)}</div></div></div>"""
    return Built("File manager", C.page("Files", css, _window(t, "Documents", inner), t), [DESKTOP], _comps("window-chrome", "sidebar-tree", "toolbar", "file-grid", "inspector"))


@template("desktop_ide", "desktop", 4)
def desktop_ide(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng, dark=True)
    proj = C.brand_name(rng).lower()
    kw, fn, st, cm, num = t.accent, t.warning, t.success, t.muted, hsl(t.hue + 160, 60, 70)
    fname = rng.choice(["rate_limiter", "scheduler", "parser", "cache"])
    code = [
        f'<span style="color:{kw}">import</span> {{ <span style="color:{fn}">Clock</span> }} <span style="color:{kw}">from</span> <span style="color:{st}">"./clock"</span>;',
        "",
        f'<span style="color:{cm}">// Token bucket with lazy refill. Seeded {rng.randint(100, 999)}.</span>',
        f'<span style="color:{kw}">export class</span> <span style="color:{fn}">Bucket</span> {{',
        f'  <span style="color:{kw}">private</span> tokens = <span style="color:{num}">{rng.randint(10, 100)}</span>;',
        f'  <span style="color:{kw}">constructor</span>(<span style="color:{kw}">private</span> rate: <span style="color:{fn}">number</span>, <span style="color:{kw}">private</span> clock = <span style="color:{kw}">new</span> <span style="color:{fn}">Clock</span>()) {{}}',
        "",
        f'  <span style="color:{fn}">take</span>(n = <span style="color:{num}">1</span>): <span style="color:{fn}">boolean</span> {{',
        f'    <span style="color:{kw}">this</span>.<span style="color:{fn}">refill</span>();',
        f'    <span style="color:{kw}">if</span> (<span style="color:{kw}">this</span>.tokens &lt; n) <span style="color:{kw}">return</span> <span style="color:{num}">false</span>;',
        f'    <span style="color:{kw}">this</span>.tokens -= n;',
        f'    <span style="color:{kw}">return</span> <span style="color:{num}">true</span>;',
        "  }",
        "",
        f'  <span style="color:{kw}">private</span> <span style="color:{fn}">refill</span>() {{',
        f'    <span style="color:{kw}">const</span> dt = <span style="color:{kw}">this</span>.clock.<span style="color:{fn}">elapsed</span>();',
        f'    <span style="color:{kw}">this</span>.tokens = Math.<span style="color:{fn}">min</span>(<span style="color:{num}">{rng.randint(50, 500)}</span>, <span style="color:{kw}">this</span>.tokens + dt * <span style="color:{kw}">this</span>.rate);',
        "  }",
        "}",
    ]
    lines = "".join(f'<div class="ln{" cur" if i == 8 else ""}"><span class="no">{i + 1}</span><span>{c or "&nbsp;"}</span></div>' for i, c in enumerate(code))
    tree_items = [("src", 0, True), ("components", 1, True), (f"{fname}.ts", 2, False), ("clock.ts", 2, False), ("index.ts", 1, False), ("tests", 0, True), (f"{fname}.test.ts", 1, False), ("package.json", 0, False), ("tsconfig.json", 0, False), ("README.md", 0, False)]
    tree = "".join(f'<div class="ti{" on" if n == f"{fname}.ts" else ""}" style="padding-left:{12 + lv * 14}px">{C.icon("folder" if isdir else "file", 14, t.brand if isdir else t.muted)}{n}</div>' for n, lv, isdir in tree_items)
    mini = "".join(f'<i style="width:{rng.randint(20, 90)}%;background:{rng.choice([kw, fn, st, cm, t.muted])}"></i>' for _ in range(40))
    css = f"""body{{background:var(--bg);color:var(--text);font-family:{t.font_body};font-size:13px;width:1440px;height:900px;display:grid;grid-template-columns:48px 240px 1fr;grid-template-rows:1fr 24px;overflow:hidden}}
.act{{background:var(--surface2);display:flex;flex-direction:column;align-items:center;gap:22px;padding-top:16px;color:var(--muted);grid-row:1}}.act .on{{color:var(--text)}}
.exp{{background:var(--surface);border-right:1px solid var(--border);grid-row:1}}.eh{{padding:12px 14px;font-size:11px;font-weight:700;letter-spacing:1px;color:var(--muted)}}
.ti{{display:flex;gap:6px;align-items:center;padding:4px 12px;color:var(--text)}}.ti.on{{background:var(--brand-soft)}}
.ed{{display:flex;flex-direction:column;min-width:0;grid-row:1}}.tabs{{display:flex;background:var(--surface);border-bottom:1px solid var(--border)}}
.tab{{padding:9px 16px;display:flex;gap:8px;align-items:center;color:var(--muted);border-right:1px solid var(--border)}}.tab.on{{background:var(--bg);color:var(--text);border-top:2px solid var(--brand)}}
.crumbs{{padding:6px 18px;color:var(--muted);font-size:12px}}.code{{flex:1;display:flex;font-family:{t.font_mono};font-size:14px;line-height:22px;position:relative}}
.lines{{flex:1}}.ln{{display:flex;white-space:pre}}.ln.cur{{background:var(--surface2)}}.no{{width:56px;text-align:right;padding-right:20px;color:var(--muted);opacity:.6;flex:none}}
.mini{{width:80px;padding:6px 10px;display:flex;flex-direction:column;gap:3px;opacity:.5}}.mini i{{display:block;height:2px}}
.term{{height:190px;border-top:1px solid var(--border);background:var(--surface);font-family:{t.font_mono};padding:0 16px}}.th{{display:flex;gap:20px;padding:9px 0;font-size:11px;letter-spacing:1px;color:var(--muted)}}.th .on{{color:var(--text);border-bottom:1px solid var(--brand)}}
.term pre{{font-family:inherit;line-height:1.6;color:var(--text)}}.sb{{grid-column:1/4;background:var(--brand);color:var(--on-brand);display:flex;gap:18px;align-items:center;padding:0 12px;font-size:12px}}.sb .r{{margin-left:auto;display:flex;gap:18px}}"""
    body = f"""<div class="act"><span class="on">{C.icon('file', 22)}</span>{C.icon('search', 22)}{C.icon('git', 22)}{C.icon('play', 22, 'none' if False else t.muted)}{C.icon('grid', 22)}</div>
<div class="exp"><div class="eh">EXPLORER — {proj.upper()}</div>{tree}</div>
<div class="ed"><div class="tabs"><div class="tab on">{C.icon('code', 14, t.accent)}{fname}.ts</div><div class="tab">{C.icon('code', 14, t.accent)}clock.ts</div><div class="tab">{C.icon('file', 14)}README.md</div></div>
<div class="crumbs">src › components › {fname}.ts › Bucket › take</div><div class="code"><div class="lines">{lines}</div><div class="mini">{mini}</div></div>
<div class="term"><div class="th"><span>PROBLEMS</span><span>OUTPUT</span><span class="on">TERMINAL</span></div><pre><span style="color:{st}">✓</span> {fname}.test.ts ({rng.randint(4, 12)} tests) {rng.randint(10, 90)}ms
<span style="color:{st}">✓</span> clock.test.ts (3 tests) {rng.randint(3, 20)}ms

 Test Files  <span style="color:{st}">2 passed</span> (2)
<span style="color:{t.brand}">❯</span> </pre></div></div>
<div class="sb">{C.icon('git', 14, t.on_brand)} main*<span>⊘ 0  ⚠ {rng.randint(0, 3)}</span><div class="r"><span>Ln 9, Col 18</span><span>Spaces: 2</span><span>UTF-8</span><span>TypeScript</span></div></div>"""
    return Built(f"{proj} — IDE", C.page(f"{fname}.ts", css, body, t), [DESKTOP], _comps("activity-bar", "file-tree", "editor-tabs", "code-editor", "minimap", "terminal-panel", "status-bar"), tags=["dark", "monospace"])


# =============================================================== GAMING
@template("game_settings", "gaming", 2)
def game_settings(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng, dark=True, head=rng.choice(["Impact, 'Arial Black', sans-serif", "'Arial Black', Arial, sans-serif"]))
    def slider(lbl, v):
        return f'<div class="row"><span>{lbl}</span><div class="sl"><div class="tr"><i style="width:{v}%"></i><b style="left:{v}%"></b></div><span class="v">{v}</span></div></div>'
    def opt(lbl, vals, i):
        return f'<div class="row"><span>{lbl}</span><div class="opt">‹ <b>{vals[i]}</b> ›</div></div>'
    def tog(lbl, on):
        return f'<div class="row"><span>{lbl}</span><div class="tg{" on" if on else ""}"><i></i></div></div>'
    video = opt("Resolution", ["1920 × 1080", "2560 × 1440", "3840 × 2160"], rng.randint(0, 2)) + opt("Display mode", ["Fullscreen", "Borderless", "Windowed"], rng.randint(0, 2)) + opt("Texture quality", ["Low", "Medium", "High", "Ultra"], rng.randint(1, 3)) + tog("V-Sync", rng.random() < 0.5) + slider("Field of view", rng.randint(40, 95)) + tog("Motion blur", rng.random() < 0.5)
    audio = slider("Master volume", rng.randint(40, 100)) + slider("Music", rng.randint(10, 90)) + slider("Effects", rng.randint(30, 100)) + slider("Voice chat", rng.randint(20, 100)) + tog("Subtitles", True)
    controls = opt("Invert Y axis", ["Off", "On"], 0) + slider("Mouse sensitivity", rng.randint(20, 80)) + "".join(f'<div class="row"><span>{a}</span><div class="key">{k}</div></div>' for a, k in [("Sprint", "SHIFT"), ("Interact", "E"), ("Inventory", "TAB")])
    css = f"""body{{background:radial-gradient(ellipse at 30% 0%,{hsl(t.hue, 50, 18)},var(--bg) 70%);color:var(--text);font-family:{t.font_body};width:1440px;height:900px;overflow:hidden;padding:56px 110px}}
h1{{font-family:{t.font_head};font-size:54px;letter-spacing:3px;text-transform:uppercase}}h1 span{{color:var(--brand)}}
.tabs{{display:flex;gap:6px;margin:26px 0 22px}}.tabs button{{padding:12px 30px;font-weight:800;letter-spacing:2px;text-transform:uppercase;color:var(--muted);background:var(--surface);clip-path:polygon(10px 0,100% 0,calc(100% - 10px) 100%,0 100%)}}
.tabs button.on{{background:var(--brand);color:var(--on-brand)}}.panel{{display:none;width:860px}}.panel.on{{display:block}}
.row{{display:flex;justify-content:space-between;align-items:center;padding:16px 22px;border-bottom:1px solid var(--border);background:linear-gradient(90deg,var(--surface),transparent);font-size:16px;margin-bottom:4px}}
.opt{{font-weight:700;color:var(--muted)}}.opt b{{color:var(--text);display:inline-block;width:160px;text-align:center}}
.sl{{display:flex;align-items:center;gap:16px}}.tr{{position:relative;width:260px;height:6px;background:var(--surface2)}}.tr i{{display:block;height:100%;background:var(--brand)}}
.tr b{{position:absolute;top:-6px;width:6px;height:18px;background:var(--text);margin-left:-3px}}.v{{width:36px;text-align:right;font-family:{t.font_mono}}}
.tg{{width:52px;height:26px;border-radius:13px;background:var(--surface2);position:relative}}.tg i{{position:absolute;top:3px;left:3px;width:20px;height:20px;border-radius:50%;background:var(--muted)}}
.tg.on{{background:var(--brand)}}.tg.on i{{left:29px;background:#fff}}.key{{border:1px solid var(--muted);padding:5px 14px;border-radius:4px;font-family:{t.font_mono};font-weight:700}}
.foot{{position:absolute;bottom:44px;left:110px;right:110px;display:flex;gap:28px;color:var(--muted);font-weight:700;letter-spacing:1px}}.foot b{{border:1px solid var(--muted);padding:2px 8px;border-radius:4px;margin-right:8px;color:var(--text)}}"""
    body = f"""<h1>Settings <span>//</span></h1><div class="tabs"><button class="on" data-p="video">Video</button><button data-p="audio">Audio</button><button data-p="controls">Controls</button></div>
<div class="panel on" id="video">{video}</div><div class="panel" id="audio">{audio}</div><div class="panel" id="controls">{controls}</div>
<div class="foot"><span><b>ESC</b>Back</span><span><b>R</b>Reset defaults</span><span style="margin-left:auto"><b>ENTER</b>Apply</span></div>"""
    js = """document.querySelectorAll('.tabs button').forEach(b=>b.onclick=()=>{document.querySelectorAll('.tabs button').forEach(x=>x.classList.toggle('on',x===b));document.querySelectorAll('.panel').forEach(p=>p.classList.toggle('on',p.id===b.dataset.p));});"""
    tests = [FunctionalTest(name="audio tab shows audio settings", steps=[_click("Audio")], expect=[TestExpectation(type="text_visible", text="Master volume"), TestExpectation(type="text_hidden", text="Resolution")]),
             FunctionalTest(name="controls tab shows key bindings", steps=[_click("Controls")], expect=[TestExpectation(type="text_visible", text="Mouse sensitivity")])]
    states = [ChallengeState(name="audio", description="After clicking the 'Audio' tab.", steps=[_click("Audio")]),
              ChallengeState(name="controls", description="After clicking the 'Controls' tab.", steps=[_click("Controls")])]
    return Built("Game settings", C.page("Settings", css, body, t, js), [DESKTOP], _comps("tabs", "option-cycler", "slider", "toggle", "keybind"), tests, states,
                 "The Video / Audio / Controls tabs switch the visible settings list. Audio contains 'Master volume', 'Music', 'Effects', 'Voice chat', 'Subtitles'. Controls contains 'Invert Y axis', 'Mouse sensitivity' and key bindings. Only the active tab's settings are visible.",
                 ["interactive", "dark"])


@template("game_inventory", "gaming", 3)
def game_inventory(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng, dark=True)
    rar = {"common": "#8a94a6", "rare": "#3b82f6", "epic": "#a855f7", "legendary": "#f59e0b"}
    slots = ""
    names = C.sample(rng, C.ITEMS, 10)
    for i in range(30):
        if i < 10 + d * 2 and rng.random() < 0.75:
            r = rng.choices(list(rar), [6, 4, 2, 1])[0]
            shape = rng.choice(["M12 2l3 7h7l-6 5 2 8-6-5-6 5 2-8-6-5h7z", "M12 2l8 5v10l-8 5-8-5V7z", "M5 19L19 5M14 5h5v5M5 14v5h5", "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z"])
            qty = f'<span class="q">{rng.randint(2, 99)}</span>' if rng.random() < 0.3 else ""
            slots += f'<div class="s{" sel" if i == 3 else ""}" style="border-color:{rar[r]};background:linear-gradient(160deg,{rar[r]}33,transparent 70%)"><svg width="38" height="38" viewBox="0 0 24 24"><path d="{shape}" fill="{rar[r]}" fill-opacity=".85" stroke="{rar[r]}"/></svg>{qty}</div>'
        else:
            slots += '<div class="s"></div>'
    stats = [("Strength", rng.randint(10, 80)), ("Agility", rng.randint(10, 80)), ("Intellect", rng.randint(10, 80)), ("Vitality", rng.randint(10, 80)), ("Luck", rng.randint(1, 30))]
    sel_name = names[0]
    css = f"""body{{background:var(--bg);color:var(--text);font-family:{t.font_body};width:1440px;height:900px;overflow:hidden;display:grid;grid-template-columns:360px 1fr 380px;gap:28px;padding:48px}}
.p{{background:var(--surface);border:1px solid var(--border);border-radius:var(--rs);padding:24px}}h2{{font-size:13px;letter-spacing:3px;color:var(--muted);text-transform:uppercase;margin-bottom:18px}}
.hero{{height:300px;border-radius:var(--rs);background:radial-gradient(circle at 50% 40%,{hsl(t.hue, 60, 30)},transparent 70%);display:flex;align-items:center;justify-content:center}}
.lvl{{display:flex;justify-content:space-between;margin:18px 0 6px;font-weight:700}}.xp{{height:8px;background:var(--surface2);border-radius:4px}}.xp i{{display:block;height:100%;background:var(--brand);border-radius:4px;width:{rng.randint(20, 90)}%}}
.st{{display:flex;justify-content:space-between;padding:10px 0;border-bottom:1px solid var(--border);font-family:{t.font_mono}}}.st span{{color:var(--muted);font-family:{t.font_body}}}
.top{{display:flex;justify-content:space-between;align-items:center;margin-bottom:18px}}.gold{{display:flex;gap:8px;align-items:center;font-family:{t.font_mono};font-weight:700;color:#f59e0b}}
.filters{{display:flex;gap:8px;margin-bottom:16px}}.filters span{{padding:6px 14px;border-radius:999px;background:var(--surface2);font-size:13px;color:var(--muted)}}.filters .on{{background:var(--brand);color:var(--on-brand)}}
.grid{{display:grid;grid-template-columns:repeat(6,1fr);gap:10px}}.s{{aspect-ratio:1;border:1px solid var(--border);border-radius:var(--rs);background:var(--surface2);display:flex;align-items:center;justify-content:center;position:relative}}
.s.sel{{outline:2px solid #fff;outline-offset:2px}}.q{{position:absolute;right:5px;bottom:3px;font-size:11px;font-weight:700;font-family:{t.font_mono}}}
.det h3{{font-size:24px;margin:6px 0}}.tag{{color:#a855f7;font-weight:700;font-size:13px;letter-spacing:1px}}.det p{{color:var(--muted);line-height:1.5;margin:14px 0}}
.mods div{{padding:6px 0;color:var(--success);font-family:{t.font_mono}}}.btns{{display:flex;gap:10px;margin-top:22px}}.btns button{{flex:1;padding:12px;border-radius:var(--rs);font-weight:800;background:var(--brand);color:var(--on-brand)}}.btns .g{{background:var(--surface2);color:var(--text)}}"""
    body = f"""<div class="p"><h2>Character</h2><div class="hero"><svg width="160" height="220" viewBox="0 0 80 110"><circle cx="40" cy="20" r="14" fill="{t.brand}"/><path d="M18 46q22-16 44 0l-6 40H24z" fill="{t.accent}"/><path d="M24 86h12v22H24zM44 86h12v22H44z" fill="{t.brand}"/></svg></div>
<div class="lvl"><span>{rng.choice(['Ranger', 'Arcanist', 'Warden', 'Duelist'])}</span><span>Lv. {rng.randint(12, 60)}</span></div><div class="xp"><i></i></div>
<div style="margin-top:16px">{''.join(f'<div class="st"><span>{a}</span>{v}</div>' for a, v in stats)}</div></div>
<div><div class="top"><h2 style="margin:0">Inventory · {rng.randint(14, 29)}/30</h2><div class="gold">{C.icon('star', 18, '#f59e0b')}{rng.randint(1000, 99999):,}</div></div>
<div class="filters"><span class="on">All</span><span>Weapons</span><span>Armor</span><span>Consumables</span><span>Materials</span></div><div class="grid">{slots}</div></div>
<div class="p det"><h2>Details</h2><div class="tag">EPIC · {rng.choice(['ONE-HANDED', 'TRINKET', 'OFF-HAND'])}</div><h3>{sel_name}</h3>
<p>Forged in a forgotten foundry. Hums faintly when enemies are near.</p><div class="mods"><div>+{rng.randint(5, 40)} Strength</div><div>+{rng.randint(2, 15)}% Critical chance</div><div>+{rng.randint(10, 90)} Armor</div></div>
<div class="btns"><button>Equip</button><button class="g">Drop</button></div></div>"""
    return Built("Inventory screen", C.page("Inventory", css, body, t), [DESKTOP], _comps("character-panel", "stat-list", "item-grid", "rarity-slots", "detail-panel"), tags=["dark"])


@template("game_skilltree", "gaming", 5)
def game_skilltree(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng, dark=True)
    tiers = 5
    cols = 3
    W, H = 820, 700
    nodes = []
    names = C.sample(rng, C.SKILLS, 12)
    k = 0
    for tier in range(tiers):
        for c in range(cols):
            if tier in (0, tiers - 1) and c != 1:
                continue
            if k >= len(names):
                break
            state = "learned" if tier < 2 else ("available" if tier == 2 else "locked")
            nodes.append(dict(id=k, name=names[k], tier=tier, col=c, x=140 + c * 270, y=80 + tier * 135, state=state, rank=f"{rng.randint(0, 3) if state != 'locked' else 0}/3"))
            k += 1
    edges = []
    for n in nodes:
        for m in nodes:
            if m["tier"] == n["tier"] + 1 and abs(m["col"] - n["col"]) <= (1 if n["tier"] in (0, tiers - 2) else 0) + (1 if m["tier"] == tiers - 1 or n["tier"] == 0 else 0):
                edges.append((n, m))
    col = {"learned": t.brand, "available": t.warning, "locked": t.border}
    svg = [f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}">']
    for a, b in edges:
        svg.append(f'<line x1="{a["x"]}" y1="{a["y"]}" x2="{b["x"]}" y2="{b["y"]}" stroke="{col[b["state"]] if b["state"] != "locked" else t.border}" stroke-width="{4 if b["state"] == "learned" else 2}"/>')
    svg.append("</svg>")
    btns = "".join(
        f'<button class="node {n["state"]}" style="left:{n["x"] - 38}px;top:{n["y"] - 38}px" data-id="{n["id"]}" aria-label="{n["name"]}">'
        f'{C.icon(rng.choice(["bolt", "flame", "shield", "star", "heart"]), 30, col[n["state"]] if n["state"] != "locked" else t.muted)}<span class="rk">{n["rank"]}</span><span class="nm">{n["name"]}</span></button>'
        for n in nodes)
    data = {n["name"]: dict(state=n["state"], tier=n["tier"] + 1, desc=f'{rng.choice(["Deal", "Gain", "Restore"])} {rng.randint(5, 60)}% {rng.choice(["bonus damage", "movement speed", "shield strength", "cooldown reduction"])} for {rng.randint(3, 12)} seconds.') for n in nodes}
    first = nodes[0]["name"]
    import json as _json
    css = f"""body{{background:radial-gradient(circle at 40% 50%,{hsl(t.hue, 40, 12)},var(--bg) 65%);color:var(--text);font-family:{t.font_body};width:1440px;height:900px;overflow:hidden;display:flex;gap:40px;padding:60px 70px}}
.treewrap{{position:relative;width:{W}px;height:{H}px;margin-top:40px}}.treewrap svg{{position:absolute;inset:0}}
.node{{position:absolute;width:76px;height:76px;border-radius:50%;background:var(--surface);border:3px solid var(--border);display:flex;align-items:center;justify-content:center}}
.node.learned{{border-color:var(--brand);box-shadow:0 0 24px color-mix(in srgb,var(--brand) 55%,transparent)}}.node.available{{border-color:var(--warning)}}.node.locked{{opacity:.55}}
.node.sel{{outline:3px solid #fff;outline-offset:4px}}.rk{{position:absolute;bottom:-8px;right:-8px;background:var(--bg);border:1px solid var(--border);border-radius:999px;font-size:11px;padding:2px 6px;font-family:{t.font_mono}}}
.nm{{position:absolute;top:84px;font-size:12px;font-weight:700;white-space:nowrap;color:var(--muted)}}
.side{{flex:1;display:flex;flex-direction:column;gap:18px}}h1{{font-size:34px;letter-spacing:2px;text-transform:uppercase}}.pts{{color:var(--warning);font-family:{t.font_mono};font-weight:700}}
.card{{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:24px}}.card h2{{font-size:26px;margin:6px 0 10px}}.card small{{color:var(--muted);letter-spacing:2px;text-transform:uppercase}}
.card p{{color:var(--muted);line-height:1.5}}.st{{display:inline-block;margin-top:14px;padding:4px 12px;border-radius:999px;font-weight:700;font-size:12px;text-transform:uppercase;background:var(--surface2)}}
.learn{{margin-top:18px;width:100%;padding:14px;border-radius:var(--rs);background:var(--brand);color:var(--on-brand);font-weight:800;letter-spacing:1px}}
.legend{{display:flex;gap:18px;color:var(--muted);font-size:13px}}.legend i{{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:6px;vertical-align:-1px}}"""
    body = f"""<div class="treewrap">{''.join(svg)}{btns}</div><div class="side"><h1>{rng.choice(['Stormcaller', 'Bladeweaver', 'Lightbearer'])} tree</h1>
<div class="pts">{rng.randint(1, 9)} skill points available</div><div class="card"><small id="dt">Tier {data[first]['tier']}</small><h2 id="dn">{first}</h2><p id="dd">{data[first]['desc']}</p><span class="st" id="ds">{data[first]['state']}</span><button class="learn">Learn skill</button></div>
<div class="legend"><span><i style="background:{t.brand}"></i>Learned</span><span><i style="background:{t.warning}"></i>Available</span><span><i style="background:{t.border}"></i>Locked</span></div></div>"""
    js = "const D=" + _json.dumps(data) + """;document.querySelectorAll('.node').forEach(n=>n.onclick=()=>{document.querySelectorAll('.node').forEach(x=>x.classList.toggle('sel',x===n));const k=n.getAttribute('aria-label'),v=D[k];
document.getElementById('dn').textContent=k;document.getElementById('dd').textContent=v.desc;document.getElementById('dt').textContent='Tier '+v.tier;document.getElementById('ds').textContent=v.state;});
document.querySelector('.node').classList.add('sel');"""
    target = nodes[-1]["name"]
    mid = nodes[len(nodes) // 2]["name"]
    tests = [FunctionalTest(name="selecting a node shows its details", steps=[TestStep(action="click", role="button", text=target)],
                            expect=[TestExpectation(type="text_visible", text=data[target]["desc"])]),
             FunctionalTest(name="selecting another node updates details", steps=[TestStep(action="click", role="button", text=mid)],
                            expect=[TestExpectation(type="text_visible", text=data[mid]["desc"]), TestExpectation(type="text_hidden", text=data[first]["desc"])])]
    states = [ChallengeState(name="last-node", description=f"After clicking the '{target}' skill node.", steps=[TestStep(action="click", role="button", text=target)])]
    detail_lines = "; ".join(f"{k}: {v['desc']}" for k, v in data.items())
    return Built("Skill tree", C.page("Skill tree", css, body, t, js), [DESKTOP], _comps("node-graph", "connectors", "skill-node", "detail-card", "legend"), tests, states,
                 "Each skill node is a button whose accessible name is the skill name. Clicking a node selects it (white outline) and updates the detail card with the skill name, its tier, its state and its description. Descriptions: " + detail_lines,
                 ["interactive", "dark", "svg"])


# =============================================================== EXPERIMENTAL
@template("exp_brutalist", "experimental", 1)
def exp_brutalist(rng: random.Random, d: int) -> Built:
    bg = rng.choice(["#f2f0e6", "#ffef3a", "#e8e8e8", "#ff4f1f"])
    ink = "#111111"
    hot = rng.choice(["#0000ff", "#ff2a6d", "#00a86b", "#111111"]) if bg != "#ff4f1f" else "#111111"
    name = C.brand_name(rng).upper()
    mono = rng.choice(MONO)
    css = f"""body{{background:{bg};color:{ink};font-family:{mono};padding:28px}}.top{{display:flex;justify-content:space-between;border:4px solid {ink};padding:12px 16px;font-weight:700;font-size:16px}}
h1{{font-family:Impact,'Arial Black',sans-serif;font-size:{rng.choice([150, 170, 190])}px;line-height:.86;letter-spacing:-4px;margin:28px 0 20px;text-transform:uppercase}}
h1 span{{color:{hot}}}.grid{{display:grid;grid-template-columns:2fr 1fr 1fr;border:4px solid {ink}}}.grid>div{{padding:22px;border-right:4px solid {ink};font-size:17px;line-height:1.45}}.grid>div:last-child{{border-right:0}}
.big{{font-size:64px;font-weight:700;line-height:1}}.btn{{display:inline-block;margin-top:28px;background:{ink};color:{bg};padding:18px 30px;font-size:20px;font-weight:700;box-shadow:8px 8px 0 {hot}}}"""
    body = f"""<div class="top"><span>{name}®</span><span>INDEX / WORK / ABOUT / CONTACT</span><span>EST. {rng.randint(1990, 2024)}</span></div>
<h1>{rng.choice(['Make', 'Break', 'Build'])} <span>loud</span><br>{rng.choice(['things', 'pages', 'noise'])}.</h1>
<div class="grid"><div>WE ARE A {rng.randint(2, 9)}-PERSON STUDIO MAKING UNAPOLOGETIC WEBSITES, IDENTITIES AND TYPE FOR PEOPLE WHO ARE TIRED OF SAFE.</div>
<div><div class="big">{rng.randint(40, 300)}</div>PROJECTS SHIPPED</div><div><div class="big">{rng.randint(3, 30)}</div>AWARDS IGNORED</div></div>
<span class="btn">START A PROJECT →</span>"""
    return Built(f"{name} brutalist", C.page(name, css, body), [DESKTOP], _comps("top-bar", "display-type", "bordered-grid", "button"), tags=["brutalist"])


@template("exp_bento", "experimental", 3)
def exp_bento(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng)
    name = C.brand_name(rng)
    css = f"""body{{background:var(--bg);color:var(--text);font-family:{t.font_body};padding:48px 80px}}
.hd{{display:flex;justify-content:space-between;align-items:end;margin-bottom:28px}}h1{{font-family:{t.font_head};font-size:46px;font-weight:{t.head_weight};letter-spacing:-1px;max-width:640px;line-height:1.05}}
.hd p{{color:var(--muted);max-width:340px;line-height:1.5}}.bento{{display:grid;grid-template-columns:repeat(4,1fr);grid-auto-rows:190px;gap:16px}}
.t{{background:var(--surface);border:1px solid var(--border);border-radius:calc(var(--r) + 8px);padding:24px;position:relative;overflow:hidden;box-shadow:var(--shadow)}}
.t h3{{font-size:19px;margin-bottom:6px}}.t p{{color:var(--muted);font-size:14px;line-height:1.45}}.w2{{grid-column:span 2}}.h2{{grid-row:span 2}}
.brand{{background:var(--brand);color:var(--on-brand);border:0}}.brand p{{color:inherit;opacity:.85}}.huge{{font-size:72px;font-weight:800;line-height:1;font-family:{t.font_mono}}}
.chip{{display:inline-block;padding:6px 12px;border-radius:999px;background:var(--surface2);font-size:12px;margin:4px 4px 0 0}}
.ql{{font-family:{t.font_head};font-size:22px;line-height:1.3}}.who{{display:flex;gap:10px;align-items:center;margin-top:16px;font-size:13px;font-weight:700}}
.abs{{position:absolute;right:-20px;bottom:-20px}}"""
    integ = C.sample(rng, ["Slack", "GitHub", "Linear", "Figma", "Notion", "Stripe", "Jira", "Zapier", "Discord", "Postgres"], 6)
    pq = C.person(rng)
    body = f"""<div class="hd"><h1>Everything your team needs, in one {rng.choice(['calm', 'fast', 'tidy'])} workspace.</h1><p>{name} brings planning, docs and delivery together so nothing slips through the cracks.</p></div>
<div class="bento"><div class="t w2 h2"><h3>Realtime roadmap</h3><p>See every initiative move as your team works.</p><div style="margin-top:22px">{C.line_chart(C.series(rng, 18, 40, 8, 2), 560, 230, t.brand, grid=t.border)}</div></div>
<div class="t brand"><h3>Uptime</h3><div class="huge">{rng.choice(['99.9', '99.99', '99.95'])}%</div><p>last 12 months</p></div>
<div class="t"><h3>Integrations</h3>{''.join(f'<span class="chip">{i}</span>' for i in integ)}</div>
<div class="t w2"><div class="ql">“{name} replaced four tools for us. Our planning meetings are half as long.”</div><div class="who">{C.avatar(pq, t.accent, 30)}{pq} · {rng.choice(['Head of Product', 'CTO', 'Design Lead'])}</div></div>
<div class="t"><h3>Shipped this week</h3><div class="huge" style="font-size:56px">{rng.randint(12, 90)}</div><p>issues closed across {rng.randint(3, 14)} teams</p></div>
<div class="t"><h3>Private by default</h3><p>SOC 2 Type II, SSO and granular permissions.</p><div class="abs">{C.icon('shield', 120, t.brand_soft, 1.5)}</div></div>
<div class="t w2"><h3>Focus time</h3><p>Hours of uninterrupted work per person, per week.</p><div style="margin-top:12px">{C.bar_chart([rng.randint(4, 30) for _ in range(12)], 560, 80, t.accent, radius=4)}</div></div></div>"""
    return Built(f"{name} bento", C.page(name, css, body, t), [DESKTOP], _comps("headline", "bento-grid", "chart-tile", "stat-tile", "quote-tile"), tags=["bento"])


@template("exp_glass", "experimental", 4)
def exp_glass(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng, dark=True)
    city = rng.choice(C.CITIES)
    temps = [rng.randint(8, 31) for _ in range(7)]
    hours = [rng.randint(6, 30) for _ in range(8)]
    css = f"""body{{width:1440px;height:900px;overflow:hidden;font-family:{t.font_body};color:#fff;background:{t.bg};position:relative}}
.blob{{position:absolute;border-radius:50%;filter:blur(40px)}}.wrap{{position:relative;display:grid;grid-template-columns:420px 1fr;gap:28px;padding:70px 90px}}
.g{{background:rgba(255,255,255,.10);border:1px solid rgba(255,255,255,.22);border-radius:28px;padding:30px;backdrop-filter:blur(18px)}}
.city{{font-size:18px;opacity:.85}}.temp{{font-size:120px;font-weight:200;line-height:1;margin:16px 0}}.cond{{font-size:22px}}.hl{{opacity:.75;margin-top:6px}}
.row{{display:grid;grid-template-columns:repeat(4,1fr);gap:18px;margin-top:28px}}.mini small{{opacity:.7;font-size:13px;display:block}}.mini b{{font-size:24px;font-weight:500}}
.right{{display:grid;gap:28px;align-content:start}}.hours{{display:flex;justify-content:space-between;text-align:center}}.hours div{{display:grid;gap:10px;font-size:15px}}
.week div{{display:grid;grid-template-columns:80px 40px 1fr 40px;gap:16px;align-items:center;padding:10px 0;border-bottom:1px solid rgba(255,255,255,.12)}}
.rng{{height:6px;border-radius:3px;background:rgba(255,255,255,.18);position:relative}}.rng i{{position:absolute;top:0;bottom:0;border-radius:3px;background:linear-gradient(90deg,{t.accent},{t.warning})}}
h4{{font-size:13px;letter-spacing:1.5px;opacity:.7;text-transform:uppercase;margin-bottom:16px;font-weight:600}}"""
    blobs = f'<div class="blob" style="width:520px;height:520px;background:{t.brand};left:-80px;top:-120px"></div><div class="blob" style="width:460px;height:460px;background:{t.accent};right:120px;bottom:-160px"></div><div class="blob" style="width:300px;height:300px;background:{t.warning};right:-60px;top:80px;opacity:.7"></div>'
    days = ["Today", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    lo_all = min(temps) - 6
    week = "".join(f'<div><span>{dname}</span><span style="opacity:.7">{tv - rng.randint(4, 9)}°</span><div class="rng"><i style="left:{(tv - 9 - lo_all) * 3}%;right:{max(0, 100 - (tv - lo_all) * 3)}%"></i></div><span>{tv}°</span></div>' for dname, tv in zip(days, temps))
    hrs = "".join(f'<div><span style="opacity:.7">{h}:00</span>{C.icon(rng.choice(["star", "bolt", "heart"]) if False else "clock", 22, "#fff", 1.5)}<b>{v}°</b></div>' for h, v in zip(range(9, 17), hours))
    body = f"""{blobs}<div class="wrap"><div class="g"><div class="city">{C.icon('home', 16, '#fff')} {city}</div><div class="temp">{temps[0]}°</div><div class="cond">{rng.choice(['Partly cloudy', 'Clear skies', 'Light rain', 'Breezy'])}</div><div class="hl">H:{temps[0] + 4}°  L:{temps[0] - 6}°</div>
<div class="row"><div class="mini"><small>Wind</small><b>{rng.randint(3, 40)} km/h</b></div><div class="mini"><small>Humidity</small><b>{rng.randint(30, 95)}%</b></div><div class="mini"><small>UV</small><b>{rng.randint(1, 10)}</b></div><div class="mini"><small>AQI</small><b>{rng.randint(10, 120)}</b></div></div></div>
<div class="right"><div class="g"><h4>Hourly forecast</h4><div class="hours">{hrs}</div></div><div class="g week"><h4>7-day forecast</h4>{week}</div></div></div>"""
    return Built(f"Weather — {city}", C.page("Weather", css, body, t), [DESKTOP], _comps("blurred-background", "glass-card", "hourly-strip", "range-bars"), tags=["glassmorphism", "layered-effects"])


@template("game_character_select", "gaming", 4)
def game_character_select(rng: random.Random, d: int) -> Built:
    t = make_tokens(rng, dark=True, head="Impact, 'Arial Black', sans-serif")
    heroes = C.sample(rng, ["Vesper", "Kael", "Oriel", "Thane", "Nyx", "Brann", "Isolde", "Rook"], 8)
    roles = ["Tank", "Support", "Assassin", "Mage", "Marksman"]
    sel = 2
    hcol = [hsl(t.hue + i * 45, 55, 45) for i in range(8)]
    cards = "".join(f'<div class="h{" on" if i == sel else ""}" style="background:linear-gradient(180deg,{c},{hsl(t.hue, 30, 10)})"><svg width="70" height="90" viewBox="0 0 70 90"><circle cx="35" cy="24" r="16" fill="rgba(255,255,255,.85)"/><path d="M8 90q4-44 27-44t27 44z" fill="rgba(255,255,255,.7)"/></svg><span>{n}</span></div>' for i, (n, c) in enumerate(zip(heroes, hcol)))
    stats = [("Durability", rng.randint(1, 5)), ("Offense", rng.randint(1, 5)), ("Mobility", rng.randint(1, 5)), ("Difficulty", rng.randint(1, 5))]
    st_html = "".join(f'<div class="s"><span>{n}</span><div class="pips">{"".join(f"<i class={chr(39)}{"on" if j < v else ""}{chr(39)}></i>" for j in range(5))}</div></div>' for n, v in stats)
    css = f"""body{{width:1440px;height:900px;overflow:hidden;background:linear-gradient(120deg,{hsl(t.hue, 40, 8)},{hsl(t.hue + 30, 50, 14)});color:#fff;font-family:{t.font_body};position:relative}}
.title{{position:absolute;top:44px;left:70px;font-family:{t.font_head};font-size:44px;letter-spacing:3px;text-transform:uppercase}}.title small{{display:block;font-family:{t.font_body};font-size:14px;letter-spacing:4px;color:var(--brand)}}
.timer{{position:absolute;top:50px;right:70px;font-family:{t.font_mono};font-size:40px;font-weight:700;border:2px solid var(--brand);padding:6px 20px}}
.big{{position:absolute;left:70px;top:170px;width:520px;height:520px;border-radius:50%;background:radial-gradient(circle,{hcol[sel]},transparent 68%);display:flex;align-items:center;justify-content:center}}
.info{{position:absolute;left:660px;top:190px;width:400px}}.info h2{{font-family:{t.font_head};font-size:84px;letter-spacing:2px;text-transform:uppercase;line-height:1}}
.role{{display:inline-block;margin:14px 0;padding:6px 14px;background:var(--brand);color:var(--on-brand);font-weight:800;letter-spacing:2px;font-size:13px}}
.info p{{opacity:.8;line-height:1.5}}.s{{display:flex;justify-content:space-between;align-items:center;padding:9px 0;border-bottom:1px solid rgba(255,255,255,.15)}}
.pips{{display:flex;gap:5px}}.pips i{{width:26px;height:8px;background:rgba(255,255,255,.18);display:block;transform:skewX(-20deg)}}.pips i.on{{background:var(--brand)}}
.ab{{position:absolute;right:70px;top:190px;display:grid;gap:12px;width:250px}}.a{{display:flex;gap:12px;align-items:center;background:rgba(255,255,255,.07);padding:10px;border-left:3px solid var(--brand)}}
.a i{{width:40px;height:40px;background:rgba(255,255,255,.15);display:flex;align-items:center;justify-content:center;font-style:normal;font-weight:800;font-family:{t.font_mono}}}.a small{{display:block;opacity:.6;font-size:12px}}
.roster{{position:absolute;left:70px;right:70px;bottom:50px;display:flex;gap:12px}}.h{{flex:1;height:130px;position:relative;display:flex;align-items:flex-end;justify-content:center;clip-path:polygon(12px 0,100% 0,calc(100% - 12px) 100%,0 100%);opacity:.6}}
.h span{{position:absolute;bottom:8px;font-weight:800;letter-spacing:1px;text-transform:uppercase;font-size:13px}}.h svg{{margin-bottom:26px}}.h.on{{opacity:1;outline:3px solid #fff;outline-offset:-3px}}
.lock{{position:absolute;right:70px;bottom:200px;padding:16px 46px;background:var(--brand);color:var(--on-brand);font-weight:900;letter-spacing:3px;font-size:18px}}"""
    abil = "".join(f'<div class="a"><i>{k}</i><div><b>{a}</b><small>{rng.randint(4, 18)}s cooldown</small></div></div>' for k, a in zip("QWER", C.sample(rng, C.SKILLS, 4)))
    body = f"""<div class="title"><small>Ranked · Round {rng.randint(1, 5)}</small>Choose your champion</div><div class="timer">0:{rng.randint(10, 59)}</div>
<div class="big"><svg width="260" height="330" viewBox="0 0 70 90"><circle cx="35" cy="24" r="16" fill="rgba(255,255,255,.9)"/><path d="M8 90q4-44 27-44t27 44z" fill="rgba(255,255,255,.75)"/></svg></div>
<div class="info"><h2>{heroes[sel]}</h2><span class="role">{rng.choice(roles).upper()}</span><p>A wanderer from the {rng.choice(['ashen', 'sunken', 'northern'])} reaches who bends {rng.choice(['light', 'storms', 'shadow'])} to her will.</p><div style="margin-top:18px">{st_html}</div></div>
<div class="ab">{abil}</div><div class="lock">LOCK IN</div><div class="roster">{cards}</div>"""
    return Built("Character select", C.page("Character select", css, body, t), [DESKTOP], _comps("title", "hero-portrait", "stat-pips", "ability-list", "roster-strip", "cta"), tags=["dark"])
