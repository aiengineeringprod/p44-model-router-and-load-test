"""Capability strategy: choose the highest-quality eligible model.

Quality is the declared evaluation score of the endpoint. Only models that already pass the
required-capability gate reach this ranking, so a missing JSON or reasoning feature can never win.
"""

from collections.abc import Sequence

from ..contracts import ModelSpec
from .base import Scores, rank_by_total

NAME = "capability"
DESCRIPTION = "Highest declared quality among eligible models that expose the required capabilities."


def rank(candidates: Sequence[ModelSpec]) -> list[tuple[str, Scores]]:
    totals = {
        spec.id: {"quality": round(spec.quality, 4), "total": round(spec.quality, 4)}
        for spec in candidates
    }
    return rank_by_total(candidates, totals)
