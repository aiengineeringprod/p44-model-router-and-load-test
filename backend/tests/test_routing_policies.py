"""Routing choice under each policy, hard constraints, and the deny-by-default rule."""

from app.contracts import RoutePolicy
from app.routing import decide
from app.routing.policy import evaluate
from tests.helpers import FIXTURE_CATALOG


def chosen(**policy) -> str | None:
    return decide(RoutePolicy(**policy), FIXTURE_CATALOG).chosen


def test_cost_policy_chooses_the_cheapest_eligible_model():
    assert chosen(strategy="cost") == "fx-economy-mini"


def test_latency_policy_chooses_the_lowest_p50():
    assert chosen(strategy="latency") == "fx-fast-json"


def test_capability_policy_chooses_the_highest_quality():
    assert chosen(strategy="capability") == "fx-premium-reasoner"


def test_balanced_policy_chooses_the_best_weighted_blend():
    assert chosen(strategy="balanced") == "fx-fast-json"


def test_required_json_removes_the_economy_model_before_ranking():
    assert chosen(strategy="cost", required_capabilities=["json"]) == "fx-fast-json"


def test_cost_ceiling_excludes_expensive_models_before_quality_is_considered():
    assert chosen(strategy="capability", max_cost_per_1k_tokens=0.002) == "fx-standard-json"


def test_latency_ceiling_leaves_only_the_fast_model():
    decision = decide(RoutePolicy(strategy="balanced", max_latency_ms=100), FIXTURE_CATALOG)
    assert decision.chosen == "fx-fast-json"
    assert decision.fallbacks == []
    rejected = {c.model_id: c.reasons for c in decision.candidates if not c.eligible}
    assert rejected["fx-premium-reasoner"] == ["over_latency_ceiling"]


def test_tier_allow_list_is_respected():
    assert chosen(strategy="cost", allowed_tiers=["premium"]) == "fx-premium-reasoner"


def test_reasoning_requirement_is_met_only_by_reasoning_models():
    assert chosen(strategy="cost", required_capabilities=["reasoning"]) == "fx-premium-reasoner"


def test_unconfigured_azure_deployments_are_never_chosen_and_say_why():
    decision = decide(RoutePolicy(strategy="latency", allowed_tiers=["standard"], required_capabilities=["json"]),
                      FIXTURE_CATALOG)
    assert decision.chosen == "fx-fast-json"
    azure = next(c for c in decision.candidates if c.model_id == "azure-standard")
    assert azure.eligible is False
    assert "not_configured" in azure.reasons


def test_fallback_chain_follows_the_same_strategy_order():
    decision = decide(RoutePolicy(strategy="cost"), FIXTURE_CATALOG)
    assert decision.fallbacks == ["fx-fast-json", "fx-standard-json", "fx-premium-reasoner"]
    assert [c.rank for c in decision.candidates if c.eligible] == [1, 2, 3, 4]


def test_no_eligible_model_denies_the_route_by_default():
    decision = decide(RoutePolicy(strategy="balanced", max_latency_ms=10), FIXTURE_CATALOG)
    assert decision.chosen is None
    assert decision.fallbacks == []
    assert all(not c.eligible for c in decision.candidates)
    assert "denied" in decision.explanation


def test_decisions_are_deterministic():
    first = decide(RoutePolicy(strategy="balanced"), FIXTURE_CATALOG)
    second = decide(RoutePolicy(strategy="balanced"), FIXTURE_CATALOG)
    assert first == second


def test_policy_reports_every_violated_constraint():
    spec = next(s for s in FIXTURE_CATALOG if s.id == "fx-premium-reasoner")
    reasons = evaluate(spec, RoutePolicy(
        strategy="cost", max_cost_per_1k_tokens=0.001, max_latency_ms=100,
        required_capabilities=["chat"], allowed_tiers=["economy"],
    ))
    assert reasons == ["tier_not_allowed", "over_cost_ceiling", "over_latency_ceiling"]
