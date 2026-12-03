"""Hard policy gate. Deny by default: a candidate is eligible only if no reason is returned.

The gate runs before any strategy. It never ranks, so a cheap model that lacks a required
capability can never be chosen just because it is cheap.
"""

from ..contracts import ModelSpec, RoutePolicy


def evaluate(spec: ModelSpec, policy: RoutePolicy) -> list[str]:
    reasons: list[str] = []
    if not spec.configured:
        reasons.append("not_configured")
    if spec.tier not in policy.allowed_tiers:
        reasons.append("tier_not_allowed")
    for capability in policy.required_capabilities:
        if capability not in spec.capabilities:
            reasons.append(f"missing_capability:{capability}")
    if policy.max_cost_per_1k_tokens is not None and spec.cost_per_1k_tokens > policy.max_cost_per_1k_tokens:
        reasons.append("over_cost_ceiling")
    if policy.max_latency_ms is not None and spec.p50_latency_ms > policy.max_latency_ms:
        reasons.append("over_latency_ceiling")
    return reasons
