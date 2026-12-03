"""Cost strategy: choose the cheapest eligible model per token."""

from collections.abc import Sequence

from ..contracts import ModelSpec
from .base import Scores, inverse_minmax, rank_by_total

NAME = "cost"
DESCRIPTION = "Cheapest eligible model per 1k tokens. Latency and quality are ignored for ranking."


def rank(candidates: Sequence[ModelSpec]) -> list[tuple[str, Scores]]:
    cost = inverse_minmax({spec.id: spec.cost_per_1k_tokens for spec in candidates})
    totals = {spec.id: {"cost": cost[spec.id], "total": cost[spec.id]} for spec in candidates}
    return rank_by_total(candidates, totals)
