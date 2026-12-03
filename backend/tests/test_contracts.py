"""Schema boundaries: positive, negative and edge cases for every externally supplied value."""

import pytest
from pydantic import ValidationError

from app.contracts import (
    LoadTestRequest,
    RoutePolicy,
    RouteRequest,
    nearest_rank,
)
from app.errors import TAXONOMY

VALID = {"tenant_id": "learning-lab", "caller_id": "local-engineer", "purpose": "Boundary check", "prompt": "x"}


def route(**overrides):
    return RouteRequest(**{**VALID, **overrides})


def test_minimal_request_is_accepted_with_safe_defaults():
    request = route()
    assert request.policy.strategy == "balanced"
    assert request.deadline_ms == 5000 and request.max_fallbacks == 2 and request.scenario == "none"


@pytest.mark.parametrize(("purpose", "ok"), [("abcd", False), ("abcde", True), ("a" * 200, True), ("a" * 201, False)])
def test_purpose_length_boundaries(purpose, ok):
    if ok:
        assert route(purpose=purpose).purpose == purpose
    else:
        with pytest.raises(ValidationError):
            route(purpose=purpose)


@pytest.mark.parametrize(("prompt", "ok"), [("", False), ("x" * 4000, True), ("x" * 4001, False)])
def test_prompt_length_boundaries(prompt, ok):
    if ok:
        route(prompt=prompt)
    else:
        with pytest.raises(ValidationError):
            route(prompt=prompt)


@pytest.mark.parametrize(("deadline", "ok"), [(49, False), (50, True), (30000, True), (30001, False)])
def test_deadline_boundaries(deadline, ok):
    if ok:
        assert route(deadline_ms=deadline).deadline_ms == deadline
    else:
        with pytest.raises(ValidationError):
            route(deadline_ms=deadline)


def test_fallback_bound_is_three():
    assert route(max_fallbacks=3).max_fallbacks == 3
    with pytest.raises(ValidationError):
        route(max_fallbacks=4)


def test_unknown_fields_are_rejected_so_identity_cannot_be_smuggled_in():
    with pytest.raises(ValidationError):
        route(tenant_id_override="other-tenant")


@pytest.mark.parametrize("bad_tenant", ["../etc", "a b", "", "x" * 81, "-leading"])
def test_identifiers_reject_path_and_space_tricks(bad_tenant):
    with pytest.raises(ValidationError):
        route(tenant_id=bad_tenant)


def test_scenario_must_be_a_known_injection():
    with pytest.raises(ValidationError):
        route(scenario="drop_all_tables")


@pytest.mark.parametrize(("ceiling", "ok"), [(0, False), (0.0001, True), (1.0, True), (1.01, False)])
def test_cost_ceiling_boundaries(ceiling, ok):
    if ok:
        RoutePolicy(max_cost_per_1k_tokens=ceiling)
    else:
        with pytest.raises(ValidationError):
            RoutePolicy(max_cost_per_1k_tokens=ceiling)


def test_duplicate_capabilities_are_collapsed_and_empty_tiers_refused():
    assert RoutePolicy(required_capabilities=["json", "json"]).required_capabilities == ["json"]
    with pytest.raises(ValidationError):
        RoutePolicy(allowed_tiers=[])


@pytest.mark.parametrize(("concurrency", "ok"), [(0, False), (1, True), (64, True), (65, False)])
def test_load_concurrency_boundaries(concurrency, ok):
    if ok:
        LoadTestRequest(concurrency=concurrency)
    else:
        with pytest.raises(ValidationError):
            LoadTestRequest(concurrency=concurrency)


def test_load_request_size_floor_and_extra_fields():
    with pytest.raises(ValidationError):
        LoadTestRequest(requests=9)
    with pytest.raises(ValidationError):
        LoadTestRequest(requests=10, unexpected=True)


def test_nearest_rank_percentiles_on_a_known_sample():
    values = [float(v) for v in range(1, 101)]
    assert nearest_rank(values, 50) == 50.0
    assert nearest_rank(values, 95) == 95.0
    assert nearest_rank(values, 99) == 99.0
    assert nearest_rank(values, 100) == 100.0
    assert nearest_rank([7.0], 99) == 7.0


def test_nearest_rank_rejects_empty_and_out_of_range_percentiles():
    with pytest.raises(ValueError):
        nearest_rank([], 50)
    with pytest.raises(ValueError):
        nearest_rank([1.0], 0)


def test_taxonomy_covers_every_category_the_prd_names():
    categories = {entry.category for entry in TAXONOMY}
    required = {"validation", "authentication", "authorization", "conflict", "dependency_timeout",
                "rate_limit", "unknown_remote_outcome", "internal"}
    assert required <= categories
