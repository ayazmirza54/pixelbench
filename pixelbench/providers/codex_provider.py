"""OpenAI models via the Codex CLI in headless mode (`codex exec`), using the CLI's own login
(a ChatGPT plan) instead of an API key.

Screenshots are attached with ``--image``; the run is ephemeral, read-only, in an empty
directory, and ignores user config and rules. Codex has no switch to replace its system
prompt or disable its agent tools, so PixelBench's system prompt is prepended to the user
message and results are labelled provider ``codex`` (not ``openai``). No per-token cost is
recorded: usage counts against the ChatGPT plan's limits.
"""

from __future__ import annotations

import asyncio
import glob
import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

from pixelbench.schemas import GenerationRequest, GenerationResponse

from .base import Provider, ProviderError


def find_codex_binary() -> str | None:
    if os.environ.get("PIXELBENCH_CODEX_BIN"):
        return os.environ["PIXELBENCH_CODEX_BIN"]
    on_path = shutil.which("codex")
    if on_path and not on_path.lower().endswith((".cmd", ".ps1")):
        return on_path
    # shortcut: native binary from the npx cache (after `npx @openai/codex`); set PIXELBENCH_CODEX_BIN if it moves.
    root = os.environ.get("LOCALAPPDATA", "")
    hits = glob.glob(os.path.join(root, "npm-cache", "_npx", "*", "node_modules", "@openai", "codex-win32-x64",
                                  "vendor", "*", "bin", "codex.exe"))
    return max(hits, key=os.path.getmtime) if hits else None


_RETRYABLE = ("rate limit", "rate_limit", "429", "overloaded", "503", "502", "timeout", "temporarily")


class CodexProvider(Provider):
    name = "codex"
    description = "OpenAI models via the Codex CLI login (your ChatGPT plan), headless, read-only."

    def configured(self) -> bool:
        return find_codex_binary() is not None

    async def supports_vision(self) -> bool:
        return True

    async def generate(self, req: GenerationRequest, context: dict[str, Any] | None = None) -> GenerationResponse:
        exe = find_codex_binary()
        if not exe:
            raise ProviderError("Codex CLI not found (run `npx @openai/codex --version` or set PIXELBENCH_CODEX_BIN)", kind="infra")
        labels = req.image_labels or [""] * len(req.images)
        listing = "\n".join(f"- Image {i + 1}: {lab or 'screenshot'}" for i, lab in enumerate(labels))
        prompt = (f"{req.system}\n\n" if req.system else "") + (f"Attached images, in order:\n{listing}\n\n" if req.images else "") + req.prompt
        with tempfile.TemporaryDirectory(prefix="pixelbench-codex-", ignore_cleanup_errors=True) as td:  # codex may still hold files
            work = Path(td) / "work"  # empty working dir; images live outside it
            work.mkdir()
            args = [exe, "exec", "--json", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config", "--ignore-rules",
                    "-s", "read-only", "-c", 'approval_policy="never"',  # headless: never wait for approval
                    "-C", str(work), "-m", self.cfg.model, "-o", str(Path(td) / "last.txt")]
            effort = (self.cfg.reasoning or {}).get("effort")
            if effort:
                args += ["-c", f"model_reasoning_effort={effort}"]
            for i, img in enumerate(req.images):
                p = Path(td) / f"image-{i + 1}.png"
                p.write_bytes(img)
                args += ["-i", str(p)]
            args.append("-")  # prompt from stdin
            t0 = time.perf_counter()
            proc = await asyncio.create_subprocess_exec(*args, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                                        stderr=asyncio.subprocess.PIPE)
            try:
                out, err = await asyncio.wait_for(proc.communicate(prompt.encode()), self.cfg.timeout_s)
            except asyncio.TimeoutError:
                proc.kill()
                raise ProviderError(f"codex exec exceeded {self.cfg.timeout_s}s", kind="infra", retryable=True) from None
            lat = time.perf_counter() - t0
            last = Path(td) / "last.txt"
            text = last.read_text(encoding="utf-8", errors="replace") if last.exists() else ""
        usage: dict[str, Any] = {}
        errors: list[str] = []
        for raw in out.decode("utf-8", "replace").splitlines():
            try:
                ev = json.loads(raw)
            except json.JSONDecodeError:
                continue
            t = ev.get("type", "")
            if t == "turn.completed":
                usage = ev.get("usage") or {}
            elif t in ("turn.failed", "error"):
                errors.append(str((ev.get("error") or {}).get("message") or ev.get("message") or ev)[:300])
            elif t == "item.completed" and not text and (ev.get("item") or {}).get("type") == "agent_message":
                text = ev["item"].get("text") or ""
        if errors or (proc.returncode and not text):
            if errors:
                msg = "; ".join(errors)
                retry = any(s in msg.lower() for s in _RETRYABLE)
            else:  # unexplained exit: keep the evidence and retry, it is usually transient
                tail = (out.decode("utf-8", "replace")[-200:] + " | " + err.decode("utf-8", "replace")[-200:]).strip()
                msg, retry = f"codex exited {proc.returncode} without an error event: {tail}", True
            raise ProviderError(msg, kind="infra", retryable=retry)
        it = usage.get("input_tokens")
        return GenerationResponse(text=text, input_tokens=it, output_tokens=usage.get("output_tokens"), cost_usd=None,
                                  latency_s=lat, provider_model_id=self.cfg.model, raw_finish_reason="completed")
