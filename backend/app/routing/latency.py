"""Latency strategy: choose the lowest declared p50 among eligible models."""

from collections.abc import Sequence

from ..contracts import ModelSpec
from .base import Scores, inverse_minmax, rank_by_total

NAME = "latency"
DESCRIPTION = "Lowest declared p50 latency among eligible models. Cost is only a tie-break."


def rank(candidates: Sequence[ModelSpec]) -> list[tuple[str, Scores]]:
    latency = inverse_minmax({spec.id: float(spec.p50_latency_ms) for spec in candidates})
    totals = {spec.id: {"latency": latency[spec.id], "total": latency[spec.id]} for spec in candidates}
    return rank_by_total(candidates, totals)
