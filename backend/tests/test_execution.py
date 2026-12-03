"""Fallback, unknown-outcome, deadline and bounded-chain behaviour, with no database."""

import pytest

from app.catalog import build_catalog
from app.config import Settings
from app.contracts import RoutePolicy
from app.execution import execute
from app.providers import build_adapters
from app.routing import decide
from tests.helpers import request_for


def _setup(strategy: str, **overrides):
    settings = Settings(database_url="postgresql+asyncpg://unused", fixture_time_scale=0.0)
    catalog = build_catalog(settings)
    adapters = build_adapters(catalog, settings)
    specs = {spec.id: spec for spec in catalog}
    policy = RoutePolicy(strategy=strategy)
    request = request_for(policy, **overrides)
    return request, decide(policy, catalog), adapters, specs


async def test_success_on_the_first_candidate_makes_one_attempt():
    request, decision, adapters, specs = _setup("balanced")
    result = await execute(request, decision, adapters, specs)
    assert result.status == "succeeded"
    assert result.chosen_model == "fx-fast-json"
    assert len(result.attempts) == 1
    assert result.usage is not None and result.usage.total_tokens > 0


async def test_a_primary_error_falls_back_to_the_next_candidate():
    request, decision, adapters, specs = _setup("balanced", scenario="primary_error")
    result = await execute(request, decision, adapters, specs)
    assert result.status == "succeeded"
    assert [a.outcome for a in result.attempts] == ["failed", "succeeded"]
    assert result.attempts[0].category == "dependency_unavailable"
    assert result.chosen_model == decision.fallbacks[0]


async def test_a_rate_limit_is_retryable_and_falls_back():
    request, decision, adapters, specs = _setup("balanced", scenario="primary_rate_limit")
    result = await execute(request, decision, adapters, specs)
    assert result.status == "succeeded"
    assert result.attempts[0].category == "rate_limit"
    assert result.attempts[0].retryable is True


async def test_a_timeout_on_a_retry_safe_endpoint_falls_back():
    request, decision, adapters, specs = _setup("balanced", scenario="primary_timeout")
    assert adapters[decision.chosen].retry_safe is True
    result = await execute(request, decision, adapters, specs)
    assert result.status == "succeeded"
    assert result.attempts[0].category == "dependency_timeout"


async def test_a_timeout_on_a_non_retry_safe_endpoint_is_an_unknown_outcome_and_stops():
    request, decision, adapters, specs = _setup("capability", scenario="primary_timeout")
    assert decision.chosen == "fx-premium-reasoner"
    assert adapters[decision.chosen].retry_safe is False
    result = await execute(request, decision, adapters, specs)
    assert result.status == "unknown_outcome"
    assert result.error is not None and result.error.category == "unknown_remote_outcome"
    assert len(result.attempts) == 1, "an unknown outcome must not start a fallback"
    assert result.attempts[0].outcome == "unknown_outcome"
    assert result.output is None


async def test_all_candidates_failing_is_bounded_and_reported_as_failed():
    request, decision, adapters, specs = _setup("balanced", scenario="all_fail", max_fallbacks=2)
    result = await execute(request, decision, adapters, specs)
    assert result.status == "failed"
    assert len(result.attempts) == 3, "one primary plus at most two fallbacks"
    assert result.error is not None and result.error.category == "dependency_unavailable"


async def test_max_fallbacks_zero_stops_after_the_primary():
    request, decision, adapters, specs = _setup("balanced", scenario="primary_error", max_fallbacks=0)
    result = await execute(request, decision, adapters, specs)
    assert result.status == "failed"
    assert len(result.attempts) == 1


async def test_a_passed_deadline_starts_no_new_call():
    request, decision, adapters, specs = _setup("balanced", deadline_ms=50)
    ticks = iter(range(0, 10_000))

    def jumping_clock() -> float:
        return float(next(ticks))  # every read moves a full second, so the 50 ms deadline is gone

    result = await execute(request, decision, adapters, specs, clock=jumping_clock)
    assert result.status == "failed"
    assert result.error is not None and result.error.code == "DEADLINE_EXCEEDED"
    assert all(a.code == "DEADLINE_EXCEEDED" for a in result.attempts)


async def test_no_eligible_model_fails_without_calling_anything():
    request, decision, adapters, specs = _setup("balanced")
    empty = decision.model_copy(update={"chosen": None, "fallbacks": []})
    result = await execute(request, empty, adapters, specs)
    assert result.status == "failed"
    assert result.attempts == []
    assert result.error is not None and result.error.code == "NO_ELIGIBLE_MODEL"


@pytest.mark.parametrize("scenario", ["primary_error", "primary_rate_limit", "primary_timeout"])
async def test_injected_failures_never_leak_provider_text(scenario):
    request, decision, adapters, specs = _setup("balanced", scenario=scenario)
    result = await execute(request, decision, adapters, specs)
    for attempt in result.attempts:
        if attempt.outcome != "succeeded":
            assert attempt.code is not None and attempt.code.isupper()
    assert request.prompt not in repr(result)
