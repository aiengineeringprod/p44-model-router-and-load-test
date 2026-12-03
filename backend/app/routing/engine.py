"""Routing engine: policy gate, then the requested strategy, then an ordered fallback chain."""

from ..contracts import CandidateScore, ModelSpec, RoutePolicy, RoutingDecision
from . import balanced, capability, cost, latency
from .policy import evaluate

STRATEGIES = {module.NAME: module for module in (cost, latency, capability, balanced)}


def describe_strategies() -> list[dict[str, str]]:
    return [{"name": name, "description": module.DESCRIPTION} for name, module in STRATEGIES.items()]


def decide(policy: RoutePolicy, catalog: list[ModelSpec]) -> RoutingDecision:
    eligible: list[ModelSpec] = []
    reasons: dict[str, list[str]] = {}
    for spec in catalog:
        found = evaluate(spec, policy)
        reasons[spec.id] = found
        if not found:
            eligible.append(spec)

    ranked = STRATEGIES[policy.strategy].rank(eligible) if eligible else []
    rank_of = {model_id: position + 1 for position, (model_id, _) in enumerate(ranked)}
    scores_of = dict(ranked)
    by_id = {spec.id: spec for spec in catalog}

    candidates: list[CandidateScore] = []
    for model_id in [model_id for model_id, _ in ranked] + sorted(
        spec.id for spec in catalog if spec.id not in rank_of
    ):
        spec = by_id[model_id]
        candidates.append(
            CandidateScore(
                model_id=spec.id,
                tier=spec.tier,
                provider=spec.provider,
                cost_per_1k_tokens=spec.cost_per_1k_tokens,
                p50_latency_ms=spec.p50_latency_ms,
                quality=spec.quality,
                capabilities=spec.capabilities,
                eligible=model_id in rank_of,
                reasons=reasons[model_id],
                scores=scores_of.get(model_id, {}),
                rank=rank_of.get(model_id),
            )
        )

    chosen = ranked[0][0] if ranked else None
    fallbacks = [model_id for model_id, _ in ranked[1:]]
    if chosen is None:
        explanation = "No catalogued model satisfies the hard policy constraints. The route is denied."
    else:
        explanation = (
            f"{policy.strategy} strategy over {len(eligible)} eligible model(s) chose {chosen}. "
            f"{len(fallbacks)} fallback(s) are ordered by the same strategy."
        )
    return RoutingDecision(
        strategy=policy.strategy,
        candidates=candidates,
        chosen=chosen,
        fallbacks=fallbacks,
        explanation=explanation,
    )
