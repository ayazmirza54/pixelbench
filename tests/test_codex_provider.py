"""codex provider: request shape, JSONL parsing and error mapping, with a fake CLI process."""

import asyncio
import json
from pathlib import Path

import pytest

from pixelbench.providers import ProviderError
from pixelbench.providers import codex_provider as cp
from pixelbench.schemas import GenerationRequest, ModelConfig


def run(monkeypatch, events, returncode=0):
    seen = {}

    class FakeProc:
        def __init__(self):
            self.returncode = returncode

        async def communicate(self, data):
            seen["stdin"] = data.decode()
            return ("\n".join(json.dumps(e) for e in events) + "\n").encode(), b""

        def kill(self):
            pass

    async def fake_exec(*args, **kw):
        seen["args"] = args
        seen["images_exist"] = [Path(args[i + 1]).exists() for i, a in enumerate(args) if a == "-i"]
        return FakeProc()

    monkeypatch.setattr(cp, "find_codex_binary", lambda: "codex")
    monkeypatch.setattr(cp.asyncio, "create_subprocess_exec", fake_exec)
    p = cp.CodexProvider(ModelConfig(provider="codex", model="gpt-x"))
    req = GenerationRequest(prompt="build it", system="SYS", images=[b"\x89PNG", b"\x89PNG"], image_labels=["Reference", "State"])
    return asyncio.run(p.generate(req)), seen


def test_success_parses_agent_message_and_usage(monkeypatch):
    events = [{"type": "thread.started"}, {"type": "item.completed", "item": {"type": "agent_message", "text": "```html\n<div/>\n```"}},
              {"type": "turn.completed", "usage": {"input_tokens": 900, "output_tokens": 300}}]
    resp, seen = run(monkeypatch, events)
    assert resp.text.startswith("```html") and resp.input_tokens == 900 and resp.output_tokens == 300 and resp.cost_usd is None
    args = seen["args"]
    assert {"--ephemeral", "--ignore-user-config", "--ignore-rules"} <= set(args) and args[args.index("-s") + 1] == "read-only"
    assert 'approval_policy="never"' in args
    assert seen["images_exist"] == [True, True] and args[-1] == "-"
    assert seen["stdin"].startswith("SYS") and "Image 2: State" in seen["stdin"]


def test_usage_limit_is_retryable(monkeypatch):
    with pytest.raises(ProviderError) as e:
        run(monkeypatch, [{"type": "turn.failed", "error": {"message": "429 rate limit reached"}}], returncode=1)
    assert e.value.kind == "infra" and e.value.retryable


def test_auth_error_not_retried(monkeypatch):
    with pytest.raises(ProviderError) as e:
        run(monkeypatch, [{"type": "error", "message": "Not logged in"}], returncode=1)
    assert not e.value.retryable


def test_unexplained_exit_is_retryable_and_keeps_evidence(monkeypatch):
    with pytest.raises(ProviderError) as e:
        run(monkeypatch, [], returncode=3)
    assert e.value.retryable and "exited 3" in str(e.value)
