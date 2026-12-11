"""Asynchronous benchmark execution engine.

Per (challenge, repeat) item: prompt -> model -> extract HTML -> static checks ->
sandboxed render at each viewport -> dynamic/embedding checks -> metrics ->
functional tests -> persist. Items are checkpointed individually, so an
interrupted run resumes by skipping finished items.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import random
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from PIL import Image

from pixelbench import BENCHMARK_VERSION, EVAL_ENGINE_VERSION, PROMPT_VERSION
from pixelbench.config import ARTIFACT_DIR
from pixelbench.evaluation import SCORING_VERSION, challenge_score, evaluate_viewport
from pixelbench.generators import GENERATOR_VERSION, load_all, load_challenge, load_suite
from pixelbench.prompts import build_prompt, extract_html
from pixelbench.providers import ProviderError, make_provider, price_for
from pixelbench.sandbox import Renderer, dynamic_checks, is_rejected, screenshot_embedding_check, static_checks
from pixelbench.schemas import Challenge, GenerationRequest, Mode, RunRequest
from pixelbench.storage.db import Result, Run, RunLog, now, session

FREE_PROVIDERS = {"mock", "ollama", "claude-code", "codex"}  # CLI providers use plan limits, not per-token billing
_CANCEL: dict[str, tuple[asyncio.AbstractEventLoop | None, asyncio.Event]] = {}


class RunRefused(Exception):
    pass


def request_cancel(run_id: str) -> bool:
    """Thread-safe: runs may execute on a worker thread's event loop."""
    entry = _CANCEL.get(run_id)
    if not entry:
        return False
    loop, ev = entry
    if loop is not None and loop.is_running():
        loop.call_soon_threadsafe(ev.set)
    else:
        ev.set()
    return True


def is_free(req: RunRequest) -> bool:
    m = req.model
    if m.provider in FREE_PROVIDERS:
        return True
    if m.provider == "openrouter" and m.model.endswith(":free"):  # OpenRouter's zero-price model variants
        return True
    return m.provider == "openai-compatible" and any(h in (m.base_url or "") for h in ("localhost", "127.0.0.1", "[::1]"))


def resolve_challenges(req: RunRequest) -> list[Challenge]:
    if req.challenge_ids:
        ids = req.challenge_ids
    else:
        try:
            ids = load_suite(req.suite)
        except KeyError:
            ids = [c.id for c in load_all("public")]
    chs = [load_challenge(i)[0] for i in ids]
    if req.category:
        chs = [c for c in chs if c.category == req.category]
    if req.mode == Mode.interactive:
        chs = [c for c in chs if c.functional_tests]
    if req.mode == Mode.responsive:
        chs = [c for c in chs if len(c.viewports) > 1]
    return chs


def estimate_tokens(ch: Challenge, req: RunRequest) -> tuple[int, int]:
    """Rough upper-bound estimate used only for pre-flight budgeting."""
    imgs = 1 + (len(ch.viewports) - 1 if req.mode == Mode.responsive else 0) + (len(ch.states) if req.mode == Mode.interactive else 0)
    per_image = 1600  # providers downscale large images; conservative upper bound
    inp = imgs * per_image + 900
    iters = req.iterations if req.mode in (Mode.self_correction, Mode.budget) else 1
    # Later iterations also carry the previous code (~output size) and one extra image.
    total_in = sum(inp + (i > 0) * (req.model.max_output_tokens + per_image) for i in range(iters))
    return total_in, iters * req.model.max_output_tokens


def estimate_cost(req: RunRequest, challenges: list[Challenge] | None = None) -> dict[str, Any]:
    challenges = challenges if challenges is not None else resolve_challenges(req)
    pi, po, src = price_for(req.model)
    tin = tout = 0
    for ch in challenges:
        a, b = estimate_tokens(ch, req)
        tin += a * req.repeats
        tout += b * req.repeats
    cost = None if pi is None else round((tin * pi + tout * po) / 1e6, 4)
    if is_free(req):
        cost = 0.0
    return {"challenges": len(challenges), "items": len(challenges) * req.repeats, "max_input_tokens": tin,
            "max_output_tokens": tout, "max_cost_usd": cost, "price_source": src or ("free/local" if is_free(req) else None),
            "note": "Upper bound assuming every response uses max_output_tokens."}


class BenchmarkRunner:
    def __init__(self, req: RunRequest, *, on_log: Callable[[str, str], None] | None = None):
        self.req = req
        self.on_log = on_log
        self.provider = make_provider(req.model)
        self.run_id = req.resume_run_id or uuid.uuid4().hex[:12]
        self.cost_spent = 0.0
        self.budget_hit = False
        self.cancel = asyncio.Event()
        _CANCEL[self.run_id] = (None, self.cancel)
        self._lock = asyncio.Lock()

    # ------------------------------------------------------------- logging
    def log(self, msg: str, level: str = "info") -> None:
        with session() as s:
            s.add(RunLog(run_id=self.run_id, level=level, message=msg[:2000]))
            s.commit()
        if self.on_log:
            self.on_log(level, msg)

    # ------------------------------------------------------------- preflight
    def preflight(self) -> list[Challenge]:
        req = self.req
        if not self.provider.is_mock and not is_free(req):
            if not req.allow_paid:
                raise RunRefused("Paid model evaluation requires explicit authorization (allow_paid / --allow-paid).")
            if req.limits.max_total_cost_usd is None:
                raise RunRefused("Paid runs require a hard spending limit (limits.max_total_cost_usd / --max-cost).")
            if price_for(req.model)[0] is None:
                raise RunRefused(f"No price known for {req.model.key}; set price_input_per_mtok/price_output_per_mtok so the spending limit can be enforced.")
        if not self.provider.configured():
            raise RunRefused(f"Provider '{req.model.provider}' is not configured ({self.provider.key_env} missing).")
        if req.mode == Mode.budget and not any([req.limits.max_total_cost_usd, req.limits.max_tokens_per_challenge, req.limits.max_seconds_per_challenge]):
            raise RunRefused("Budget mode needs at least one limit (cost, tokens or time per challenge).")
        chs = resolve_challenges(req)
        if not chs:
            raise RunRefused("No challenges match this mode/suite/category selection.")
        return chs

    # ------------------------------------------------------------- main
    async def execute(self) -> str:
        req = self.req
        _CANCEL[self.run_id] = (asyncio.get_running_loop(), self.cancel)
        chs = self.preflight()
        vision = await self.provider.supports_vision()
        if vision is False:
            raise RunRefused(f"{req.model.key} does not accept image input.")
        ids = [c.id for c in chs]
        set_hash = hashlib.sha256(",".join(sorted(ids)).encode()).hexdigest()[:16]
        done: set[tuple[str, int]] = set()
        with session() as s:
            run = s.get(Run, self.run_id)
            if run is None:
                run = Run(
                    id=self.run_id, status="running", provider=req.model.provider, model=req.model.model,
                    model_key=req.model.key, model_version=req.model.model_version,
                    model_config_json=req.model.model_dump(), mode=req.mode.value, suite=req.suite if not req.challenge_ids else "custom",
                    challenge_ids=ids, challenge_set_hash=set_hash, repeats=req.repeats, iterations=req.iterations,
                    limits=req.limits.model_dump(), benchmark_version=BENCHMARK_VERSION, prompt_version=PROMPT_VERSION,
                    engine_version=EVAL_ENGINE_VERSION, scoring_version=SCORING_VERSION, generator_version=GENERATOR_VERSION,
                    is_mock=self.provider.is_mock, trust="mock" if self.provider.is_mock else "community",
                    n_items=len(chs) * req.repeats, total_cost_usd=0.0,
                )
                s.add(run)
            else:
                run.status = "running"
                done = {(r.challenge_id, r.repeat_idx) for r in run.results if r.status != "infra_failure"}
                for r in list(run.results):
                    if r.status == "infra_failure":
                        s.delete(r)
                self.cost_spent = run.total_cost_usd or 0.0
            s.commit()
        self.log(f"run {self.run_id}: {req.model.key} mode={req.mode.value} challenges={len(chs)} repeats={req.repeats}"
                 + (f" (resuming, {len(done)} items already done)" if done else ""))
        if vision is None:
            self.log("image-input support could not be verified without a paid call; proceeding", "warn")
        sem = asyncio.Semaphore(req.concurrency)
        status = "completed"
        try:
            async with Renderer() as renderer:
                with session() as s:
                    s.get(Run, self.run_id).environment = renderer.environment()
                    s.commit()

                async def guarded(ch: Challenge, rep: int):
                    async with sem:
                        if self.cancel.is_set() or self.budget_hit:
                            return
                        await self._item(renderer, ch, rep)

                await asyncio.gather(*(guarded(c, r) for c in chs for r in range(req.repeats) if (c.id, r) not in done))
            if self.cancel.is_set():
                status = "cancelled"
            elif self.budget_hit:
                status = "budget_exhausted"
        except Exception as e:  # noqa: BLE001
            status = "failed"
            self.log(f"run failed: {type(e).__name__}: {e}", "error")
            with session() as s:
                s.get(Run, self.run_id).error = f"{type(e).__name__}: {e}"[:2000]
                s.commit()
        finally:
            _CANCEL.pop(self.run_id, None)
        with session() as s:
            run = s.get(Run, self.run_id)
            run.status = status
            run.finished_at = now()
            s.commit()
        self.log(f"run {status}")
        return self.run_id

    # ------------------------------------------------------------- one item
    async def _call(self, gen: GenerationRequest, ctx: dict[str, Any]):
        cfg = self.req.model
        last: ProviderError | None = None
        for attempt in range(cfg.max_retries + 1):
            try:
                return await asyncio.wait_for(self.provider.generate(gen, ctx), cfg.timeout_s + 30)
            except asyncio.TimeoutError:
                last = ProviderError(f"generation exceeded {cfg.timeout_s}s", kind="infra", retryable=True)
            except ProviderError as e:
                last = e
                if not e.retryable:
                    raise
            except Exception as e:  # noqa: BLE001 - an adapter bug must fail this item, not the whole run
                raise ProviderError(f"{type(e).__name__}: {e}"[:400], kind="infra") from e
            if attempt < cfg.max_retries:
                delay = 0 if self.provider.is_mock else min(60, 2 ** attempt * 3 + random.random())
                self.log(f"retrying after error ({last}); attempt {attempt + 2}/{cfg.max_retries + 1} in {delay:.0f}s", "warn")
                await asyncio.sleep(delay)
        raise last  # type: ignore[misc]

    def _check_budget(self, ch: Challenge) -> bool:
        lim = self.req.limits.max_total_cost_usd
        if lim is None or self.provider.is_mock:
            return True
        pi, po, _ = price_for(self.req.model)
        if pi is None:
            return True if is_free(self.req) else False
        a, b = estimate_tokens(ch, self.req.model_copy(update={"iterations": 1}))
        est = (a * pi + b * po) / 1e6
        if self.cost_spent + est > lim:
            self.budget_hit = True
            self.log(f"spending limit reached: spent ${self.cost_spent:.4f}, next call could cost up to ${est:.4f} (limit ${lim})", "warn")
            return False
        return True

    async def _item(self, renderer: Renderer, ch: Challenge, rep: int) -> None:
        req = self.req
        _, cdir = load_challenge(ch.id)
        out_dir = ARTIFACT_DIR / self.run_id / ch.id / f"r{rep}"
        t_item = time.perf_counter()
        vps = ch.viewports if req.mode == Mode.responsive else ch.viewports[:1]
        primary = ch.viewports[0]
        ref_png = cdir / f"reference-{primary.name}.png"
        ref_img = Image.open(ref_png)
        images = [ref_png.read_bytes()]
        labels = [f"Reference screenshot — {primary.name} {primary.width}x{primary.height}:"]
        if req.mode == Mode.responsive:
            for v in ch.viewports[1:]:
                images.append((cdir / f"reference-{v.name}.png").read_bytes())
                labels.append(f"Reference screenshot — {v.name} {v.width}x{v.height}:")
        if req.mode == Mode.interactive:
            for st in ch.states:
                images.append((cdir / st.screenshot).read_bytes())
                labels.append(f"State '{st.name}' — {st.description}")
        ref_doms = {v.name: json.loads((cdir / f"dom-{v.name}.json").read_text(encoding="utf-8")) for v in vps}

        n_iter = req.iterations if req.mode in (Mode.self_correction, Mode.budget) else 1
        history: list[dict[str, Any]] = []
        tot_in = tot_out = 0
        tot_cost: float | None = 0.0
        tot_lat = 0.0
        final: dict[str, Any] | None = None
        status, error = "ok", None
        prev_code = prev_png = None
        ctx: dict[str, Any] = {}
        if self.provider.is_mock:  # only mocks may see the reference bundle (see providers/mock.py)
            ctx = {"challenge_dir": cdir, "viewport_name": primary.name, "seed": ch.seed + rep, "expected_text": ch.expected_text}

        for it in range(n_iter):
            if self.cancel.is_set():
                break
            lim = req.limits
            if it > 0 and lim.max_seconds_per_challenge and time.perf_counter() - t_item > lim.max_seconds_per_challenge:
                self.log(f"{ch.id} r{rep}: time budget reached after {it} iteration(s)")
                break
            if it > 0 and lim.max_tokens_per_challenge and tot_in + tot_out >= lim.max_tokens_per_challenge:
                self.log(f"{ch.id} r{rep}: token budget reached after {it} iteration(s)")
                break
            async with self._lock:
                if not self._check_budget(ch):
                    if it == 0:
                        return  # not started: leave unrecorded so a resumed run can do it
                    break
            system, prompt = build_prompt(ch, req.mode.value, previous_code=prev_code)
            gen = GenerationRequest(prompt=prompt, system=system, images=list(images), image_labels=list(labels), previous_code=prev_code)
            if prev_png is not None:
                gen.images.append(prev_png)
                gen.image_labels.append("Your render (previous attempt):")
            if self.provider.is_mock:
                ctx["iteration"] = it
            idir = out_dir / f"i{it}"
            idir.mkdir(parents=True, exist_ok=True)
            try:
                resp = await self._call(gen, ctx)
            except ProviderError as e:
                if it == 0:
                    status, error = ("infra_failure" if e.kind == "infra" else "model_failure"), str(e)
                self.log(f"{ch.id} r{rep} i{it}: provider error ({e.kind}): {e}", "error")
                break
            tot_lat += resp.latency_s
            tot_in += resp.input_tokens or 0
            tot_out += resp.output_tokens or 0
            if resp.cost_usd is None:
                tot_cost = None
            elif tot_cost is not None:
                tot_cost += resp.cost_usd
            async with self._lock:
                self.cost_spent += resp.cost_usd or 0.0
            (idir / "response.txt").write_text(resp.text, encoding="utf-8")
            html = extract_html(resp.text)
            entry: dict[str, Any] = {"iteration": it, "latency_s": round(resp.latency_s, 3), "input_tokens": resp.input_tokens,
                                     "output_tokens": resp.output_tokens, "cost_usd": resp.cost_usd,
                                     "provider_model_id": resp.provider_model_id, "finish_reason": resp.raw_finish_reason}
            if not html:
                entry.update(status="model_failure", error="no HTML found in response", overall=0.0)
                history.append(entry)
                final = {"status": "model_failure", "error": "no HTML found in response", "entry": entry}
                break
            (idir / "candidate.html").write_text(html, encoding="utf-8")
            evaluated = await self._evaluate(renderer, ch, cdir, html, vps, ref_doms, ref_img, idir, rep)
            entry.update(status=evaluated["status"], overall=evaluated["score"]["overall"] if evaluated.get("score") else 0.0,
                         artifacts=evaluated["artifacts"], flags=[f["code"] for f in evaluated["flags"]])
            history.append(entry)
            final = evaluated | {"entry": entry}
            self.log(f"{ch.id} r{rep} i{it}: {evaluated['status']} score={entry['overall']:.1f}"
                     + (f" flags={entry['flags']}" if entry["flags"] else ""))
            prev_code = html
            png = evaluated["artifacts"].get(f"screenshot-{primary.name}")
            prev_png = (ARTIFACT_DIR / png).read_bytes() if png else None
            if evaluated["status"] == "model_failure":
                break

        if final is None and status == "ok":
            return  # cancelled before anything happened
        rel = lambda p: p  # noqa: E731
        with session() as s:
            score = (final or {}).get("score") or {}
            st = status if status != "ok" else final["status"]
            res = Result(
                run_id=self.run_id, challenge_id=ch.id, category=ch.category.value, difficulty=ch.difficulty, repeat_idx=rep,
                status=st, overall=0.0 if st in ("model_failure", "rejected") else score.get("overall"),
                metrics=score.get("metrics", {}), details=(final or {}).get("details", {}),
                applied_weights=score.get("applied_weights", {}), flags=(final or {}).get("flags", []),
                functional=(final or {}).get("functional", []), iterations=history,
                artifacts={k: rel(v) for k, v in ((final or {}).get("artifacts") or {}).items()},
                input_tokens=tot_in if history else None, output_tokens=tot_out if history else None,
                cost_usd=(round(tot_cost, 6) if tot_cost is not None else None) if history else None,
                latency_s=round(tot_lat, 3) if history else None, total_time_s=round(time.perf_counter() - t_item, 3),
                error=error or (final or {}).get("error"),
            )
            s.add(res)
            run = s.get(Run, self.run_id)
            run.n_done += 1
            run.total_input_tokens += tot_in
            run.total_output_tokens += tot_out
            if tot_cost is None:
                pass
            elif run.total_cost_usd is not None:
                run.total_cost_usd = round(run.total_cost_usd + tot_cost, 6)
            if history and history[-1].get("provider_model_id"):
                run.provider_model_id = history[-1]["provider_model_id"]
            s.commit()

    async def _evaluate(self, renderer: Renderer, ch: Challenge, cdir: Path, html: str, vps, ref_doms, ref_img,
                        idir: Path, rep: int) -> dict[str, Any]:
        flags = [f.dict() for f in static_checks(html)]
        artifacts: dict[str, str] = {"code": str((idir / "candidate.html").relative_to(ARTIFACT_DIR).as_posix()),
                                     "response": str((idir / "response.txt").relative_to(ARTIFACT_DIR).as_posix())}
        if is_rejected(flags):
            return {"status": "rejected", "flags": flags, "artifacts": artifacts, "score": None, "details": {}, "error": "rejected by static checks"}
        evals: dict[str, dict] = {}
        for vp in vps:
            png = idir / f"candidate-{vp.name}.png"
            r = await renderer.render(html, vp, png)
            if not r.ok:
                return {"status": "model_failure", "flags": flags, "artifacts": artifacts, "score": None, "details": {},
                        "error": f"render failed ({r.error_kind}): {r.error}"}
            artifacts[f"screenshot-{vp.name}"] = png.relative_to(ARTIFACT_DIR).as_posix()
            ref_dom = ref_doms[vp.name]
            flags += [f.dict() for f in dynamic_checks(r.stats, vp.width, max(r.height, vp.height), len(r.texts),
                                                       len(ref_dom["texts"]), r.blocked_requests)]
            if vp is vps[0]:
                flags += [f.dict() for f in screenshot_embedding_check(html, ref_img)]
                if r.console_errors:
                    artifacts["console"] = "\n".join(r.console_errors[:20])
            heat = idir / f"heatmap-{vp.name}.png"
            ev = await asyncio.to_thread(evaluate_viewport, cdir / f"reference-{vp.name}.png", png, ref_dom, r.texts, vp.width, heat)
            artifacts[f"heatmap-{vp.name}"] = heat.relative_to(ARTIFACT_DIR).as_posix()
            evals[vp.name] = ev
        functional = None
        if self.req.mode == Mode.interactive and ch.functional_tests:
            functional = await renderer.run_functional(html, ch.viewports[0], ch.functional_tests)
        prim = evals[vps[0].name]
        score = challenge_score(prim, [evals[v.name] for v in vps[1:]], functional)
        details = {"viewports": {k: v["details"] | {"metrics": v["metrics"]} for k, v in evals.items()}}
        status = "rejected" if is_rejected(flags) else "ok"
        return {"status": status, "flags": flags, "artifacts": artifacts, "score": score, "details": details,
                "functional": functional or [], "error": "rejected by anti-cheat checks" if status == "rejected" else None}


async def run_benchmark(req: RunRequest, on_log=None) -> str:
    return await BenchmarkRunner(req, on_log=on_log).execute()
