"""claude-code provider: request shape, result parsing and error mapping, with a fake CLI process."""

import asyncio
import json

import pytest

from pixelbench.providers import ProviderError
from pixelbench.providers import claude_code_provider as ccp
from pixelbench.schemas import GenerationRequest, ModelConfig


class FakeProc:
    def __init__(self, lines):
        self.lines = lines
        self.returncode = 0
        self.stdin_data = None

    async def communicate(self, data):
        self.stdin_data = data
        return ("\n".join(json.dumps(l) for l in self.lines) + "\n").encode(), b""

    def kill(self):
        pass


def run(monkeypatch, lines):
    seen = {}

    async def fake_exec(*args, **kw):
        seen["args"], seen["env"] = args, kw["env"]
        seen["proc"] = FakeProc(lines)
        return seen["proc"]

    monkeypatch.setattr(ccp, "find_claude_binary", lambda: "claude")
    monkeypatch.setattr(ccp.asyncio, "create_subprocess_exec", fake_exec)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "parent-session")
    p = ccp.ClaudeCodeProvider(ModelConfig(provider="claude-code", model="claude-haiku-5-5"))
    req = GenerationRequest(prompt="build it", system="SYS", images=[b"\x89PNG"], image_labels=["Reference:"])
    return asyncio.run(p.generate(req)), seen


def test_success_parses_result_and_isolates_cli(monkeypatch):
    lines = [{"type": "system"}, {"type": "result", "is_error": False, "result": "```html\n<div>x</div>\n```",
             "usage": {"input_tokens": 100, "cache_read_input_tokens": 20, "output_tokens": 50},
             "modelUsage": {"claude-haiku-5-5": {}}, "stop_reason": "end_turn"}]
    resp, seen = run(monkeypatch, lines)
    assert resp.text.startswith("```html") and resp.input_tokens == 120 and resp.output_tokens == 50
    assert resp.cost_usd is None and resp.provider_model_id == "claude-haiku-5-5"
    args = seen["args"]
    assert args[args.index("--tools") + 1] == "" and args[args.index("--system-prompt") + 1] == "SYS"
    assert "--strict-mcp-config" in args and args[args.index("--setting-sources") + 1] == ""
    assert "CLAUDE_CODE_SESSION_ID" not in seen["env"]  # parent session must not leak
    msg = json.loads(seen["proc"].stdin_data)
    assert [b["type"] for b in msg["message"]["content"]] == ["text", "image", "text"]


def test_rate_limit_is_retryable_infra(monkeypatch):
    with pytest.raises(ProviderError) as e:
        run(monkeypatch, [{"type": "result", "is_error": True, "api_error": "rate_limit", "result": "limit reached"}])
    assert e.value.kind == "infra" and e.value.retryable


def test_not_logged_in_is_not_retried(monkeypatch):
    with pytest.raises(ProviderError) as e:
        run(monkeypatch, [{"type": "result", "is_error": True, "api_error": "no_credential", "result": "Not logged in"}])
    assert e.value.kind == "infra" and not e.value.retryable
