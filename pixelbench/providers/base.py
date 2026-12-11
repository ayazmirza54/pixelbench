"""Provider-independent adapter interface, secrets and pricing."""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from pixelbench.config import SECRETS_FILE
from pixelbench.schemas import GenerationRequest, GenerationResponse, ModelConfig


class ProviderError(Exception):
    """kind='infra' (network, 5xx, rate limit, auth) or 'model' (refusal, empty/invalid output)."""

    def __init__(self, message: str, *, kind: str = "infra", retryable: bool = False, status: int | None = None):
        super().__init__(message)
        self.kind = kind
        self.retryable = retryable
        self.status = status


def get_secret(name: str) -> str | None:
    v = os.environ.get(name)
    if v:
        return v
    if SECRETS_FILE.exists():
        try:
            return json.loads(SECRETS_FILE.read_text(encoding="utf-8")).get(name) or None
        except (OSError, json.JSONDecodeError):
            return None
    return None


def set_secret(name: str, value: str | None) -> None:
    SECRETS_FILE.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, str] = {}
    if SECRETS_FILE.exists():
        data = json.loads(SECRETS_FILE.read_text(encoding="utf-8") or "{}")
    if value:
        data[name] = value
    else:
        data.pop(name, None)
    SECRETS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        os.chmod(SECRETS_FILE, 0o600)
    except OSError:
        pass


_PRICING_FILE = Path(__file__).with_name("pricing.json")


def pricing_table() -> dict[str, Any]:
    return json.loads(_PRICING_FILE.read_text(encoding="utf-8"))


def price_for(cfg: ModelConfig) -> tuple[float | None, float | None, str | None]:
    """Per-million-token prices; explicit config wins, then the shipped table. None = unknown."""
    if cfg.price_input_per_mtok is not None and cfg.price_output_per_mtok is not None:
        return cfg.price_input_per_mtok, cfg.price_output_per_mtok, "user-config"
    entry = pricing_table()["models"].get(cfg.key) or pricing_table()["models"].get(f"*/{cfg.model}")
    if entry:
        return entry["input"], entry["output"], entry.get("source")
    return None, None, None


def compute_cost(cfg: ModelConfig, in_tok: int | None, out_tok: int | None) -> float | None:
    pi, po, _ = price_for(cfg)
    if pi is None or in_tok is None or out_tok is None:
        return None
    return round((in_tok * pi + out_tok * po) / 1_000_000, 6)


class Provider(ABC):
    name: str = "base"
    is_mock: bool = False
    key_env: str | None = None
    description: str = ""

    def __init__(self, cfg: ModelConfig):
        self.cfg = cfg

    def api_key(self) -> str | None:
        return get_secret(self.key_env) if self.key_env else None

    def configured(self) -> bool:
        return self.key_env is None or bool(self.api_key())

    @abstractmethod
    async def generate(self, req: GenerationRequest, context: dict[str, Any] | None = None) -> GenerationResponse:
        ...

    async def supports_vision(self) -> bool | None:
        """True/False when known, None when it cannot be determined without a paid call."""
        return None
