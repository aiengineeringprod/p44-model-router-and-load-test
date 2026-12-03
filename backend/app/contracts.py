"""Versioned Pydantic contracts for the P44 model router and load-test service.

Every boundary (HTTP request, persisted record, routing decision, load-test report) is typed here.
Model output never reaches these types directly: tenant and caller identity come only from the
authenticated principal, and policy values are validated before routing.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

CONTRACT_VERSION = "p44.v1"
POLICY_VERSION = "routing-policy/2026-12-01.1"
LOADTEST_SCHEMA_VERSION = "p44.loadtest.v1"

Identifier = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")]
Strategy = Literal["cost", "latency", "capability", "balanced"]
Tier = Literal["economy", "standard", "premium"]
Capability = Literal["chat", "json", "reasoning"]
Scenario = Literal["none", "primary_error", "primary_rate_limit", "primary_timeout", "all_fail"]
RouteStatus = Literal["in_progress", "succeeded", "failed", "unknown_outcome"]
AttemptOutcome = Literal["succeeded", "failed", "unknown_outcome"]
ErrorCategory = Literal[
    "validation",
    "authentication",
    "authorization",
    "conflict",
    "policy_denied",
    "dependency_timeout",
    "dependency_unavailable",
    "rate_limit",
    "unknown_remote_outcome",
    "internal",
]
Role = Literal["engineer", "operator"]


class Principal(BaseModel):
    """Identity resolved from X-API-Key. The only source of tenant and caller identity."""

    model_config = ConfigDict(extra="forbid")

    tenant_id: Identifier
    caller_id: Identifier
    role: Role


class RoutePolicy(BaseModel):
    """Caller-supplied routing policy. Hard constraints filter; the strategy ranks what remains."""

    model_config = ConfigDict(extra="forbid")

    strategy: Strategy = "balanced"
    max_cost_per_1k_tokens: float | None = Field(default=None, gt=0, le=1)
    max_latency_ms: int | None = Field(default=None, ge=10, le=60000)
    required_capabilities: list[Capability] = Field(default_factory=list, max_length=3)
    allowed_tiers: list[Tier] = Field(
        default_factory=lambda: ["economy", "standard", "premium"], min_length=1, max_length=3
    )

    @field_validator("required_capabilities", "allowed_tiers")
    @classmethod
    def _dedupe(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(value))


class RouteRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "tenant_id": "learning-lab",
                    "caller_id": "local-engineer",
                    "purpose": "Route a summarisation request under a latency budget",
                    "prompt": "Summarise why deadlines matter for model calls.",
                    "policy": {
                        "strategy": "latency",
                        "max_latency_ms": 500,
                        "required_capabilities": ["json"],
                        "allowed_tiers": ["economy", "standard", "premium"],
                    },
                    "deadline_ms": 5000,
                    "max_fallbacks": 2,
                    "scenario": "none",
                    "contract_version": "p44.v1",
                }
            ]
        },
    )

    tenant_id: Identifier
    caller_id: Identifier
    purpose: str = Field(min_length=5, max_length=200)
    prompt: str = Field(min_length=1, max_length=4000)
    policy: RoutePolicy = Field(default_factory=RoutePolicy)
    deadline_ms: int = Field(default=5000, ge=50, le=30000)
    max_fallbacks: int = Field(default=2, ge=0, le=3)
    scenario: Scenario = "none"
    contract_version: Literal["p44.v1"] = CONTRACT_VERSION


class ModelSpec(BaseModel):
    """One routable endpoint. Fixture endpoints are offline; Azure entries exist only when configured."""

    model_config = ConfigDict(extra="forbid")

    id: str
    provider: Literal["fixture", "azure_openai"]
    tier: Tier
    cost_per_1k_tokens: float = Field(gt=0)
    p50_latency_ms: int = Field(gt=0)
    quality: float = Field(ge=0, le=1)
    capabilities: list[Capability]
    retry_safe: bool
    configured: bool
    description: str


class CandidateScore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_id: str
    tier: Tier
    provider: Literal["fixture", "azure_openai"]
    cost_per_1k_tokens: float
    p50_latency_ms: int
    quality: float
    capabilities: list[Capability]
    eligible: bool
    reasons: list[str]
    scores: dict[str, float]
    rank: int | None


class RoutingDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: Literal["p44.v1"] = CONTRACT_VERSION
    policy_version: str = POLICY_VERSION
    strategy: Strategy
    candidates: list[CandidateScore]
    chosen: str | None
    fallbacks: list[str]
    explanation: str


class ErrorInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: ErrorCategory
    code: str
    message: str
    retryable: bool


class Attempt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    number: int
    model_id: str
    outcome: AttemptOutcome
    category: ErrorCategory | None = None
    code: str | None = None
    latency_ms: float
    retryable: bool


class Usage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estimated_input_tokens: int
    output_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    price_note: str = "Illustrative fixture prices, not billing data."


class RouteRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: Literal["p44.v1"] = CONTRACT_VERSION
    id: str
    tenant_id: str
    caller_id: str
    purpose: str
    idempotency_key: str
    status: RouteStatus
    strategy: Strategy
    deadline_ms: int
    max_fallbacks: int
    scenario: Scenario
    decision: RoutingDecision | None
    chosen_model: str | None
    output: str | None
    attempts: list[Attempt]
    usage: Usage | None
    latency_ms: float | None
    error: ErrorInfo | None
    request_fingerprint: str
    request_id: str
    trace_id: str
    created_at: datetime
    completed_at: datetime | None


class TaxonomyEntry(BaseModel):
    category: ErrorCategory
    retryable: bool
    http_status: int
    meaning: str


class LoadTestRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"concurrency": 8, "requests": 200, "seed": 7}]},
    )

    concurrency: int = Field(default=8, ge=1, le=64)
    requests: int = Field(default=200, ge=10, le=1000)
    seed: int = Field(default=7, ge=0, le=2**31 - 1)


class LatencyStats(BaseModel):
    model_config = ConfigDict(extra="forbid")

    p50_ms: float
    p95_ms: float
    p99_ms: float
    mean_ms: float
    min_ms: float
    max_ms: float


class LoadTestScenario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    description: str
    concurrency: int
    requests: int
    seed: int
    strategy_mix: dict[str, float]
    injection_mix: dict[str, float]
    mode: Literal["in_process", "http"]


class LoadTestEnvironment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hardware: str
    python: str
    platform: str


class LoadTestReport(BaseModel):
    """Schema of record for a load-test run. Latencies are measured wall-clock, never estimated."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["p44.loadtest.v1"] = LOADTEST_SCHEMA_VERSION
    id: str
    scenario: LoadTestScenario
    environment: LoadTestEnvironment
    started_at: datetime
    finished_at: datetime
    duration_s: float = Field(ge=0)
    total: int = Field(ge=0)
    succeeded: int = Field(ge=0)
    failed: int = Field(ge=0)
    unknown_outcome: int = Field(ge=0)
    error_rate: float = Field(ge=0, le=1)
    throughput_rps: float = Field(ge=0)
    latency_ms: LatencyStats
    by_strategy: dict[str, int]
    by_model: dict[str, int]


class ApiExample(BaseModel):
    """Marker type so OpenAPI shows the error envelope used by every non-2xx response."""

    error: dict[str, Any]
    request_id: str


def nearest_rank(sorted_values: list[float], percentile: float) -> float:
    """Nearest-rank percentile on an ascending list. Deterministic and documented in the README."""
    if not sorted_values:
        raise ValueError("percentile of an empty sample is undefined")
    if not 0 < percentile <= 100:
        raise ValueError("percentile must be in (0, 100]")
    rank = math.ceil(percentile / 100 * len(sorted_values))
    return float(sorted_values[max(rank, 1) - 1])
