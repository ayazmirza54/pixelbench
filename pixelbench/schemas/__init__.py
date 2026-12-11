"""Pydantic schemas shared by the generator, runner, evaluator, API and CLI."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class Category(str, Enum):
    landing = "landing"
    dashboard = "dashboard"
    mobile = "mobile"
    desktop = "desktop"
    gaming = "gaming"
    experimental = "experimental"


CATEGORY_LABELS = {
    "landing": "Landing Pages",
    "dashboard": "Dashboards",
    "mobile": "Mobile Interfaces",
    "desktop": "Desktop Applications",
    "gaming": "Gaming Interfaces",
    "experimental": "Experimental Interfaces",
}

DIFFICULTY_LABELS = {1: "Basic", 2: "Intermediate", 3: "Advanced", 4: "Expert", 5: "Extreme"}


class Mode(str, Enum):
    one_shot = "one-shot"
    self_correction = "self-correction"
    responsive = "responsive"
    interactive = "interactive"
    budget = "budget"


class Viewport(BaseModel):
    name: str = "desktop"
    width: int = 1440
    height: int = 900
    device_scale_factor: float = 1.0


# ---------------------------------------------------------------- functional tests
class TestStep(BaseModel):
    action: Literal["click", "fill", "press", "hover"]
    # Targets are located by visible text / role / placeholder so tests do not
    # depend on the candidate's DOM structure.
    text: str | None = None
    role: str | None = None
    placeholder: str | None = None
    value: str | None = None


class TestExpectation(BaseModel):
    type: Literal["text_visible", "text_hidden", "count_text_visible"]
    text: str
    count: int | None = None


class FunctionalTest(BaseModel):
    name: str
    steps: list[TestStep] = Field(default_factory=list)
    expect: list[TestExpectation] = Field(default_factory=list)


class ComponentMeta(BaseModel):
    kind: str
    label: str | None = None


class ChallengeState(BaseModel):
    """An additional interface state (for interactive mode)."""

    name: str
    description: str
    steps: list[TestStep]
    screenshot: str | None = None  # file name relative to challenge dir


class Challenge(BaseModel):
    id: str
    title: str
    category: Category
    difficulty: int = Field(ge=1, le=5)
    seed: int
    split: Literal["public", "private"] = "public"
    template: str
    generator_version: str
    viewports: list[Viewport]
    # Public: shown to models in interactive mode.
    interaction_description: str | None = None
    states: list[ChallengeState] = Field(default_factory=list)
    # Hidden: never sent to models.
    components: list[ComponentMeta] = Field(default_factory=list)
    expected_text: list[str] = Field(default_factory=list)
    functional_tests: list[FunctionalTest] = Field(default_factory=list)
    eval_config: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    source: Literal["generated", "imported"] = "generated"

    def public_view(self) -> dict[str, Any]:
        """Fields safe to publish in the challenge library (no hidden tests)."""
        return self.model_dump(
            include={
                "id", "title", "category", "difficulty", "seed", "split", "template",
                "generator_version", "viewports", "interaction_description", "tags", "source",
            }
        ) | {"states": [s.model_dump(include={"name", "description", "screenshot"}) for s in self.states]}


# ---------------------------------------------------------------- models / runs
class ModelConfig(BaseModel):
    provider: str
    model: str
    model_version: str | None = None
    base_url: str | None = None
    temperature: float = 0.0
    max_output_tokens: int = 16000
    reasoning: dict[str, Any] | None = None
    timeout_s: float = 300.0
    max_retries: int = 3
    vision: Literal["auto", "yes", "no"] = "auto"
    price_input_per_mtok: float | None = None
    price_output_per_mtok: float | None = None

    @property
    def key(self) -> str:
        return f"{self.provider}/{self.model}"


class Limits(BaseModel):
    max_total_cost_usd: float | None = None
    max_tokens_per_challenge: int | None = None
    max_seconds_per_challenge: float | None = None
    max_iterations: int = 1


class RunRequest(BaseModel):
    model: ModelConfig
    mode: Mode = Mode.one_shot
    suite: str = "core"
    challenge_ids: list[str] | None = None
    category: Category | None = None
    repeats: int = Field(1, ge=1, le=10)
    iterations: int = Field(1, ge=1, le=10)
    concurrency: int = Field(2, ge=1, le=16)
    limits: Limits = Field(default_factory=Limits)
    allow_paid: bool = False
    resume_run_id: str | None = None


class GenerationRequest(BaseModel):
    prompt: str
    images: list[bytes] = Field(default_factory=list)
    image_labels: list[str] = Field(default_factory=list)
    system: str | None = None
    previous_code: str | None = None


class GenerationResponse(BaseModel):
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    latency_s: float = 0.0
    provider_model_id: str | None = None
    raw_finish_reason: str | None = None
