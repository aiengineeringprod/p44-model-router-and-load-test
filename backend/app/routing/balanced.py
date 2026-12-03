"""Balanced strategy: a weighted blend of cost, latency and quality.

Weights are fixed and versioned with POLICY_VERSION. Cost and latency are inverted min-max scores,
quality is min-max scaled. With one candidate every component is 1.0.
"""

from collections.abc import Sequence

from ..contracts import ModelSpec
from .base import Scores, inverse_minmax, minmax, rank_by_total

NAME = "balanced"
DESCRIPTION = "Weighted blend: 40% cost, 30% latency, 30% quality, each min-max normalised across eligible models."
WEIGHTS = {"cost": 0.4, "latency": 0.3, "quality": 0.3}


def rank(candidates: Sequence[ModelSpec]) -> list[tuple[str, Scores]]:
    cost = inverse_minmax({spec.id: spec.cost_per_1k_tokens for spec in candidates})
    latency = inverse_minmax({spec.id: float(spec.p50_latency_ms) for spec in candidates})
    quality = minmax({spec.id: spec.quality for spec in candidates})
    totals: dict[str, Scores] = {}
    for spec in candidates:
        blend = (
            WEIGHTS["cost"] * cost[spec.id]
            + WEIGHTS["latency"] * latency[spec.id]
            + WEIGHTS["quality"] * quality[spec.id]
        )
        totals[spec.id] = {
            "cost": cost[spec.id],
            "latency": latency[spec.id],
            "quality": quality[spec.id],
            "total": round(blend, 4),
        }
    return rank_by_total(candidates, totals)
