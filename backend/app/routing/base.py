"""Shared scoring helpers for routing strategies.

A strategy ranks ELIGIBLE candidates only. Hard constraints are applied earlier, in
routing/policy.py, so a strategy can never choose a model the policy excluded.
Every score is in [0, 1] where higher is better, and it is rounded for stable output.
"""

from collections.abc import Callable, Sequence

from ..contracts import ModelSpec

Scores = dict[str, float]


def inverse_minmax(values: dict[str, float]) -> dict[str, float]:
    """1.0 for the smallest value (best when smaller is better), 0.0 for the largest."""
    low, high = min(values.values()), max(values.values())
    if high == low:
        return {key: 1.0 for key in values}
    return {key: round((high - value) / (high - low), 4) for key, value in values.items()}


def minmax(values: dict[str, float]) -> dict[str, float]:
    """1.0 for the largest value (best when larger is better), 0.0 for the smallest."""
    low, high = min(values.values()), max(values.values())
    if high == low:
        return {key: 1.0 for key in values}
    return {key: round((value - low) / (high - low), 4) for key, value in values.items()}


def rank_by_total(
    candidates: Sequence[ModelSpec], totals: dict[str, Scores]
) -> list[tuple[str, Scores]]:
    """Sort by total score, then cheaper, then faster, then id, so ties are deterministic."""
    by_id = {spec.id: spec for spec in candidates}

    def key(model_id: str) -> tuple:
        spec = by_id[model_id]
        return (-totals[model_id]["total"], spec.cost_per_1k_tokens, spec.p50_latency_ms, model_id)

    return [(model_id, totals[model_id]) for model_id in sorted(by_id, key=key)]


RankFn = Callable[[Sequence[ModelSpec]], list[tuple[str, Scores]]]
