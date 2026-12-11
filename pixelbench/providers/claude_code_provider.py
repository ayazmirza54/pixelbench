"""Claude via the Claude Code CLI in headless mode (`claude -p`), using the CLI's own login
(a Claude subscription) instead of an API key.

Kept as close to a plain API call as the CLI allows: images are sent as content blocks via
``--input-format stream-json``, PixelBench's system prompt replaces Claude Code's, and all
tools, MCP servers, user settings/plugins/hooks and CLAUDE.md discovery are disabled.
Results are still labelled provider ``claude-code``, not ``anthropic``, because the CLI may
add its own request framing. Usage counts against the plan's limits; no per-token cost is
recorded (``total_cost_usd`` from the CLI is an API-equivalent estimate, not money spent).
"""

from __future__ import annotations

import asyncio
import base64
import glob
import json
import os
import shutil
import tempfile
import time
from typing import Any

from pixelbench.schemas import GenerationRequest, GenerationResponse

from .base import Provider, ProviderError

# Env vars from a parent Claude Code session that must not leak into the benchmark process.
_STRIP_PREFIXES = ("CLAUDE_CODE_", "CLAUDE_AGENT_SDK_", "CLAUDECODE", "ANTHROPIC_", "CLAUDE_EFFORT", "CLAUDE_PID")


def find_claude_binary() -> str | None:
    if os.environ.get("PIXELBENCH_CLAUDE_BIN"):
        return os.environ["PIXELBENCH_CLAUDE_BIN"]
    on_path = shutil.which("claude")
    if on_path:
        return on_path
    # Claude desktop app's bundled CLI (Windows).
    root = os.environ.get("LOCALAPPDATA", "")
    hits = glob.glob(os.path.join(root, "Claude-Data", "*", "claude-code", "*", "*", "claude.exe"))
    return max(hits, key=os.path.getmtime) if hits else None


class ClaudeCodeProvider(Provider):
    name = "claude-code"
    description = "Claude via the Claude Code CLI login (your Claude plan), headless, tools off."

    def configured(self) -> bool:
        return find_claude_binary() is not None

    async def supports_vision(self) -> bool:
        return True

    async def generate(self, req: GenerationRequest, context: dict[str, Any] | None = None) -> GenerationResponse:
        exe = find_claude_binary()
        if not exe:
            raise ProviderError("Claude Code CLI not found (set PIXELBENCH_CLAUDE_BIN)", kind="infra")
        content: list[dict[str, Any]] = []
        for img, label in zip(req.images, req.image_labels or [""] * len(req.images)):
            if label:
                content.append({"type": "text", "text": label})
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                       "data": base64.standard_b64encode(img).decode()}})
        content.append({"type": "text", "text": req.prompt})
        line = json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n"
        args = [exe, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
                "--model", self.cfg.model, "--tools", "", "--strict-mcp-config", "--setting-sources", "",
                "--no-session-persistence", "--max-turns", "1",
                "--system-prompt", req.system or "You are an expert frontend engineer."]
        effort = (self.cfg.reasoning or {}).get("effort")
        if effort:
            args += ["--effort", effort]
        env = {k: v for k, v in os.environ.items() if not k.startswith(_STRIP_PREFIXES)}
        env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] = str(self.cfg.max_output_tokens)
        t0 = time.perf_counter()
        with tempfile.TemporaryDirectory(prefix="pixelbench-cc-") as cwd:  # empty dir: no CLAUDE.md
            proc = await asyncio.create_subprocess_exec(*args, cwd=cwd, env=env, stdin=asyncio.subprocess.PIPE,
                                                        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            try:
                out, err = await asyncio.wait_for(proc.communicate(line.encode()), self.cfg.timeout_s)
            except asyncio.TimeoutError:
                proc.kill()
                raise ProviderError(f"claude -p exceeded {self.cfg.timeout_s}s", kind="infra", retryable=True) from None
        lat = time.perf_counter() - t0
        result = None
        for raw in out.decode("utf-8", "replace").splitlines():
            try:
                ev = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if ev.get("type") == "result":
                result = ev
        if result is None:
            raise ProviderError(f"no result from claude -p (exit {proc.returncode}): {err.decode('utf-8', 'replace')[-300:]}", kind="infra")
        if result.get("is_error"):
            api_err = str(result.get("api_error") or "")
            msg = f"{api_err or 'error'}: {str(result.get('result'))[:300]}"
            retry = any(s in (api_err + msg).lower() for s in ("rate", "overloaded", "429", "529", "5xx", "timeout"))
            if result.get("stop_reason") == "refusal":
                raise ProviderError(f"model refused: {msg}", kind="model")
            raise ProviderError(msg, kind="infra", retryable=retry)
        u = result.get("usage") or {}
        it = (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0)
        models = list((result.get("modelUsage") or {}).keys())
        return GenerationResponse(text=result.get("result") or "", input_tokens=it or None,
                                  output_tokens=u.get("output_tokens"), cost_usd=None, latency_s=lat,
                                  provider_model_id=models[0] if models else self.cfg.model,
                                  raw_finish_reason=result.get("stop_reason"))
