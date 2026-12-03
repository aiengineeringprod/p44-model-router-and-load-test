"""The declared load-test workload. One scenario, versioned by name.

Workload: each request is a routing request with a strategy drawn from STRATEGY_MIX, a 30% chance of
requiring JSON output, and a failure injection drawn from INJECTION_MIX. The generator is seeded, so
the same (requests, seed) pair always produces the same payloads. Latency is measured on the
machine that runs the test. Nothing in this file is a benchmark claim by itself.
"""

import random
from typing import Any

SCENARIO_NAME = "routing-mix-v1"
DESCRIPTION = (
    "Mixed routing workload: 40% balanced, 20% each cost, latency and capability, 30% of requests "
    "require JSON output, and about 10% of requests inject a primary-attempt failure."
)
STRATEGY_MIX: dict[str, float] = {"balanced": 0.4, "cost": 0.2, "latency": 0.2, "capability": 0.2}
INJECTION_MIX: dict[str, float] = {
    "none": 0.90,
    "primary_error": 0.05,
    "primary_rate_limit": 0.03,
    "primary_timeout": 0.02,
}
JSON_SHARE = 0.3
PROMPTS = [
    "Summarise why deadlines matter for model calls.",
    "Classify this support ticket as billing, access or other.",
    "Extract the invoice number and total from the attached text.",
    "Explain fallback ordering in one paragraph.",
    "Draft a two-line status update for the on-call channel.",
]


def _weighted(rng: random.Random, mix: dict[str, float]) -> str:
    return rng.choices(list(mix), weights=list(mix.values()), k=1)[0]


def build_requests(total: int, seed: int, tenant_id: str, caller_id: str) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    payloads: list[dict[str, Any]] = []
    for _ in range(total):
        strategy = _weighted(rng, STRATEGY_MIX)
        required = ["json"] if rng.random() < JSON_SHARE else []
        payloads.append({
            "tenant_id": tenant_id,
            "caller_id": caller_id,
            "purpose": f"Load test {SCENARIO_NAME} routing workload",
            "prompt": rng.choice(PROMPTS),
            "policy": {"strategy": strategy, "required_capabilities": required},
            "deadline_ms": 5000,
            "max_fallbacks": 2,
            "scenario": _weighted(rng, INJECTION_MIX),
            "contract_version": "p44.v1",
        })
    return payloads
