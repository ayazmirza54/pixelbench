"""PixelBench command-line interface."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Optional

import typer

from pixelbench import BENCHMARK_VERSION, EVAL_ENGINE_VERSION, PROMPT_VERSION, __version__
from pixelbench.schemas import Category, Limits, Mode, RunRequest, Viewport

app = typer.Typer(help="PixelBench — Every pixel counts.", no_args_is_help=True, add_completion=False)


def _echo_log(level: str, msg: str) -> None:
    color = {"error": typer.colors.RED, "warn": typer.colors.YELLOW}.get(level)
    typer.secho(f"[{level}] {msg}", fg=color)


def _model(spec: str, **kw):
    from pixelbench.providers import parse_model

    return parse_model(spec, **kw)


@app.command()
def run(
    model: str = typer.Option(..., "--model", "-m", help="provider/model, e.g. anthropic/claude-opus-5-5 or mock/oracle"),
    suite: str = typer.Option("core", help="Suite manifest name"),
    challenge: Optional[list[str]] = typer.Option(None, "--challenge", "-c", help="Challenge id(s); overrides --suite"),
    category: Optional[Category] = typer.Option(None),
    mode: Mode = typer.Option(Mode.one_shot),
    iterations: int = typer.Option(1, min=1, max=10, help="Self-correction / budget iterations (1, 3, 5, 10)"),
    repeats: int = typer.Option(1, min=1, max=10, help="Independent runs per challenge"),
    concurrency: int = typer.Option(2, min=1, max=16),
    max_cost: Optional[float] = typer.Option(None, help="Hard spending limit in USD (required for paid models)"),
    max_tokens_per_challenge: Optional[int] = typer.Option(None),
    max_seconds_per_challenge: Optional[float] = typer.Option(None),
    allow_paid: bool = typer.Option(False, "--allow-paid", help="Authorize calls that cost money"),
    temperature: float = typer.Option(0.0),
    max_output_tokens: int = typer.Option(16000),
    effort: Optional[str] = typer.Option(None, help="Reasoning effort (provider-specific, e.g. low|medium|high)"),
    base_url: Optional[str] = typer.Option(None),
    model_version: Optional[str] = typer.Option(None),
    price_in: Optional[float] = typer.Option(None, help="USD per 1M input tokens"),
    price_out: Optional[float] = typer.Option(None, help="USD per 1M output tokens"),
    timeout: float = typer.Option(300.0),
    resume: Optional[str] = typer.Option(None, help="Resume an interrupted run id"),
    estimate_only: bool = typer.Option(False, "--estimate", help="Print the cost estimate and exit"),
):
    """Run a benchmark."""
    from pixelbench.runner import RunRefused, estimate_cost, run_benchmark
    from pixelbench.storage.queries import run_dict
    from pixelbench.storage import Run, session

    cfg = _model(model, temperature=temperature, max_output_tokens=max_output_tokens, base_url=base_url,
                 model_version=model_version, price_input_per_mtok=price_in, price_output_per_mtok=price_out,
                 timeout_s=timeout, reasoning={"effort": effort} if effort else None)
    req = RunRequest(model=cfg, mode=mode, suite=suite, challenge_ids=challenge or None, category=category,
                     repeats=repeats, iterations=iterations, concurrency=concurrency, allow_paid=allow_paid,
                     limits=Limits(max_total_cost_usd=max_cost, max_tokens_per_challenge=max_tokens_per_challenge,
                                   max_seconds_per_challenge=max_seconds_per_challenge, max_iterations=iterations),
                     resume_run_id=resume)
    est = estimate_cost(req)
    typer.echo(f"Estimate: {json.dumps(est)}")
    if estimate_only:
        return
    try:
        run_id = asyncio.run(run_benchmark(req, on_log=_echo_log))
    except RunRefused as e:
        typer.secho(f"Refused: {e}", fg=typer.colors.RED)
        raise typer.Exit(2)
    with session() as s:
        d = run_dict(s.get(Run, run_id), with_results=True)
    typer.secho(f"\nRun {run_id}: {d['status']}  mean score {d['mean_score']}  cost {d['total_cost_usd']}", bold=True)
    for r in d["results"]:
        typer.echo(f"  {r['challenge_id']:10} r{r['repeat_idx']} {r['status']:14} {r['overall'] if r['overall'] is not None else '-':>6}  {','.join(f['code'] for f in r['flags'])}")


@app.command()
def compare(
    models: str = typer.Option(..., help="Comma-separated provider/model list"),
    suite: str = "core",
    mode: Mode = Mode.one_shot,
    max_cost: Optional[float] = typer.Option(None, help="Hard spending limit per model in USD"),
    allow_paid: bool = typer.Option(False, "--allow-paid"),
    concurrency: int = 2,
):
    """Run several models on the same suite and print a comparison table."""
    from pixelbench.runner import RunRefused, run_benchmark
    from pixelbench.storage import Run, session
    from pixelbench.storage.queries import run_dict

    rows = []
    for spec in [m.strip() for m in models.split(",") if m.strip()]:
        req = RunRequest(model=_model(spec), mode=mode, suite=suite, concurrency=concurrency, allow_paid=allow_paid,
                         limits=Limits(max_total_cost_usd=max_cost))
        try:
            rid = asyncio.run(run_benchmark(req, on_log=_echo_log))
        except RunRefused as e:
            typer.secho(f"{spec}: refused: {e}", fg=typer.colors.RED)
            continue
        with session() as s:
            d = run_dict(s.get(Run, rid), with_results=True)
        rows.append((spec, d["mean_score"], d["status"], d["total_cost_usd"]))
    typer.echo("\nmodel                                   score   status        cost")
    for spec, sc, st, c in sorted(rows, key=lambda r: -(r[1] or 0)):
        typer.echo(f"{spec:38} {sc if sc is not None else '-':>6}   {st:12} {c}")


@app.command()
def generate(
    seed: Optional[int] = typer.Option(None, help="Master seed for procedural challenges"),
    count: int = typer.Option(20, min=1, max=500),
    core: bool = typer.Option(False, "--core", help="(Re)generate the core public suite"),
    private: bool = typer.Option(False, "--private", help="Write to the private (git-ignored) split"),
):
    """Generate challenges (reference HTML, screenshots, hidden metadata)."""
    from pixelbench.generators.engine import generate_core, generate_random
    from pixelbench.sandbox import Renderer

    async def go():
        async with Renderer() as r:
            if core:
                return await generate_core(r)
            if seed is None:
                raise typer.BadParameter("give --seed or --core")
            return await generate_random(r, seed, count, "private" if private else "public")

    chs = asyncio.run(go())
    for c in chs:
        typer.echo(f"{c.id:16} L{c.difficulty} {c.category.value:12} {c.template:22} {c.title}")
    typer.secho(f"{len(chs)} challenge(s) generated", fg=typer.colors.GREEN)


@app.command("import")
def import_cmd(
    html: Path = typer.Argument(..., exists=True, dir_okay=False),
    challenge_id: str = typer.Option(..., "--id"),
    title: str = typer.Option(...),
    category: Category = typer.Option(...),
    difficulty: int = typer.Option(..., min=1, max=5),
    width: int = 1440,
    height: int = 900,
    private: bool = False,
):
    """Import a hand-made HTML/CSS design as a challenge."""
    from pixelbench.generators.engine import import_html
    from pixelbench.sandbox import Renderer

    async def go():
        async with Renderer() as r:
            return await import_html(r, html, challenge_id=challenge_id, title=title, category=category.value,
                                     difficulty=difficulty, viewports=[Viewport(width=width, height=height)],
                                     split="private" if private else "public")

    c = asyncio.run(go())
    typer.secho(f"imported {c.id} ({len(c.expected_text)} text elements)", fg=typer.colors.GREEN)


@app.command()
def challenges(split: str = "public"):
    """List available challenges."""
    from pixelbench.generators import load_all

    for c in load_all(split):
        typer.echo(f"{c.id:16} L{c.difficulty} {c.category.value:12} {'interactive ' if c.functional_tests else ''}{c.title}")


@app.command()
def export(fmt: str = typer.Option("json", "--format", help="json|csv"), out: Optional[Path] = None,
           include_unverified: bool = False, include_mock: bool = False):
    """Export results (verified only by default)."""
    from pixelbench.storage.queries import export_rows, to_csv

    trust = ["verified"] + (["community"] if include_unverified else []) + (["mock"] if include_mock else [])
    rows = export_rows(trust)
    text = to_csv(rows) if fmt == "csv" else json.dumps({"benchmark_version": BENCHMARK_VERSION, "results": rows}, indent=2)
    if out:
        out.write_text(text, encoding="utf-8")
        typer.echo(f"wrote {len(rows)} rows to {out}")
    else:
        sys.stdout.write(text)


@app.command("export-static")
def export_static(out: Path = typer.Option(Path("apps/web/public/snapshot"), help="Output directory")):
    """Export a read-only static snapshot of the API for static hosting (e.g. Vercel)."""
    from pixelbench.api.static_export import export as do_export

    n = do_export(out)
    typer.secho(f"snapshot written to {out}: {n}", fg=typer.colors.GREEN)


@app.command()
def verify(run_id: str, revoke: bool = False):
    """Mark a run as verified (maintainers only). Mock runs can never be verified."""
    from pixelbench.storage import Run, session

    with session() as s:
        r = s.get(Run, run_id)
        if r is None:
            raise typer.BadParameter("unknown run")
        if r.is_mock:
            typer.secho("Refused: mock runs cannot be verified.", fg=typer.colors.RED)
            raise typer.Exit(2)
        if r.status != "completed" and not revoke:
            typer.secho(f"Refused: run status is {r.status}; only completed runs can be verified.", fg=typer.colors.RED)
            raise typer.Exit(2)
        r.trust = "community" if revoke else "verified"
        s.commit()
    typer.echo(f"{run_id}: {'verification revoked' if revoke else 'verified'}")


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000, reload: bool = False):
    """Start the API (and the built web app, if present)."""
    import uvicorn

    uvicorn.run("pixelbench.api.app:app", host=host, port=port, reload=reload)


@app.command()
def providers():
    """List provider adapters and whether they are configured."""
    from pixelbench.providers import PROVIDERS
    from pixelbench.schemas import ModelConfig

    for name, cls in PROVIDERS.items():
        p = cls(ModelConfig(provider=name, model="x"))
        typer.echo(f"{name:18} {'configured' if p.configured() else 'missing ' + str(p.key_env):28} {cls.description}")


@app.command()
def version():
    typer.echo(f"pixelbench {__version__} benchmark={BENCHMARK_VERSION} engine={EVAL_ENGINE_VERSION} prompt={PROMPT_VERSION}")


if __name__ == "__main__":
    app()
