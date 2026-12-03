"""API contract, authorisation, tenant isolation, idempotency and recovery (needs PostgreSQL)."""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.contracts import LoadTestReport, RouteRecord
from tests.conftest import ENGINEER_KEY, LEARNING_LAB, OPERATOR_KEY, OTHER_TENANT_KEY

pytestmark = pytest.mark.db

ENG = {"X-API-Key": ENGINEER_KEY}
OPS = {"X-API-Key": OPERATOR_KEY}
OTHER = {"X-API-Key": OTHER_TENANT_KEY}
BODY = {
    **LEARNING_LAB,
    "purpose": "API contract test routing",
    "prompt": "Explain why deadlines matter.",
    "policy": {"strategy": "cost"},
}


def headers(key: dict, idem: str | None = None) -> dict:
    return {**key, **({"Idempotency-Key": idem} if idem else {})}


async def test_liveness_and_readiness_report_the_database(client):
    assert (await client.get("/health/live")).json()["status"] == "alive"
    ready = await client.get("/health/ready")
    assert ready.status_code == 200 and ready.json()["checks"]["database"] == "ok"


async def test_metrics_endpoint_is_exposed_in_prometheus_text(client):
    response = await client.get("/metrics")
    assert response.status_code == 200
    assert "p44_routes" in response.text or "# HELP" in response.text


async def test_missing_or_wrong_key_is_refused_with_the_error_envelope(client):
    missing = await client.get("/api/v1/session")
    assert missing.status_code == 401
    body = missing.json()
    assert body["error"]["code"] == "AUTHENTICATION_REQUIRED"
    assert body["request_id"] and missing.headers["X-Request-ID"] == body["request_id"]
    wrong = await client.get("/api/v1/session", headers={"X-API-Key": "not-a-real-key-0123456789abcdefghijklmn"})
    assert wrong.status_code == 401


async def test_session_returns_the_principal_resolved_from_the_key(client):
    response = await client.get("/api/v1/session", headers=ENG)
    assert response.json() == {"tenant_id": "learning-lab", "caller_id": "local-engineer", "role": "engineer"}


async def test_body_tenant_that_differs_from_the_credential_is_refused_before_any_work(client):
    response = await client.post("/api/v1/routes", headers=headers(OTHER, "k-scope-1"), json=BODY)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "SCOPE_MISMATCH"
    assert (await client.get("/api/v1/routes", headers=OTHER)).json() == []


async def test_a_route_is_decided_executed_and_returned_with_evidence(client):
    response = await client.post("/api/v1/routes", headers=headers(ENG, "k-happy-1"), json=BODY)
    assert response.status_code == 200
    record = RouteRecord.model_validate(response.json())
    assert record.status == "succeeded"
    assert record.chosen_model == "fx-economy-mini"
    assert record.decision is not None and record.decision.chosen == record.chosen_model
    assert record.attempts[0].outcome == "succeeded"
    assert record.tenant_id == "learning-lab"


async def test_idempotency_replays_the_same_record_and_refuses_a_different_body(client):
    first = (await client.post("/api/v1/routes", headers=headers(ENG, "k-replay-1"), json=BODY)).json()
    again = await client.post("/api/v1/routes", headers=headers(ENG, "k-replay-1"), json=BODY)
    assert again.json()["id"] == first["id"]
    changed = {**BODY, "prompt": "A different prompt entirely."}
    conflict = await client.post("/api/v1/routes", headers=headers(ENG, "k-replay-1"), json=changed)
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"


async def test_missing_idempotency_key_is_a_validation_failure(client):
    response = await client.post("/api/v1/routes", headers=ENG, json=BODY)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_FAILED"


async def test_another_tenant_cannot_read_a_route_by_its_id(client):
    record = (await client.post("/api/v1/routes", headers=headers(ENG, "k-iso-1"), json=BODY)).json()
    own = await client.get(f"/api/v1/routes/{record['id']}", headers=ENG)
    assert own.status_code == 200
    foreign = await client.get(f"/api/v1/routes/{record['id']}", headers=OTHER)
    assert foreign.status_code == 404
    assert foreign.json()["error"]["code"] == "ROUTE_NOT_FOUND"


async def test_preview_decides_without_calling_or_storing(client):
    before = len((await client.get("/api/v1/routes", headers=ENG)).json())
    response = await client.post("/api/v1/routing/preview", headers=ENG, json=BODY)
    assert response.status_code == 200
    assert response.json()["chosen"] == "fx-economy-mini"
    assert len((await client.get("/api/v1/routes", headers=ENG)).json()) == before


async def test_a_fresh_in_progress_key_is_a_conflict_not_a_second_call(client, db_url):
    from app.contracts import RouteRequest
    from app.service import fingerprint_of

    engine = create_async_engine(db_url)
    async with engine.begin() as connection:
        await connection.execute(text(
            "INSERT INTO route_records (id, tenant_id, idempotency_key, fingerprint, status, created_at, record) "
            "VALUES ('stuck-fresh', 'learning-lab', 'k-fresh', :fp, 'in_progress', now(), "
            "'{\"status\": \"in_progress\"}'::jsonb)"
        ), {"fp": fingerprint_of(RouteRequest(**BODY))})
    await engine.dispose()
    response = await client.post("/api/v1/routes", headers=headers(ENG, "k-fresh"), json=BODY)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "REQUEST_IN_PROGRESS"


async def test_a_stale_in_progress_route_is_closed_as_an_unknown_outcome_never_success(client, db_url):
    from app.contracts import RouteRequest
    from app.service import fingerprint_of

    request = RouteRequest(**BODY)
    fingerprint = fingerprint_of(request)
    record = (
        '{"id": "stuck-stale", "tenant_id": "learning-lab", "caller_id": "local-engineer", '
        '"purpose": "API contract test routing", "idempotency_key": "k-stale", "status": "in_progress", '
        '"strategy": "cost", "deadline_ms": 5000, "max_fallbacks": 2, "scenario": "none", "decision": null, '
        '"chosen_model": null, "output": null, "attempts": [], "usage": null, "latency_ms": null, '
        '"error": null, "request_fingerprint": "' + fingerprint + '", "request_id": "r", "trace_id": "t", '
        '"created_at": "2026-01-01T00:00:00Z", "completed_at": null}'
    )
    engine = create_async_engine(db_url)
    async with engine.begin() as connection:
        await connection.execute(text(
            "INSERT INTO route_records (id, tenant_id, idempotency_key, fingerprint, status, created_at, record) "
            "VALUES ('stuck-stale', 'learning-lab', 'k-stale', :fp, 'in_progress', now() - interval '1 hour', "
            "CAST(:rec AS jsonb))"
        ), {"fp": fingerprint, "rec": record})
    await engine.dispose()
    response = await client.post("/api/v1/routes", headers=headers(ENG, "k-stale"), json=BODY)
    assert response.status_code == 200
    closed = response.json()
    assert closed["status"] == "unknown_outcome"
    assert closed["error"]["code"] == "ROUTE_INTERRUPTED"
    assert closed["chosen_model"] is None, "no model was called on the recovery path"


async def test_loadtest_requires_the_operator_role(client):
    response = await client.post("/api/v1/loadtests", headers=ENG, json={"requests": 10, "concurrency": 2})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ROLE_REQUIRED"


async def test_loadtest_returns_a_schema_valid_report_with_ordered_percentiles(client):
    response = await client.post("/api/v1/loadtests", headers=OPS, json={"requests": 20, "concurrency": 4, "seed": 3})
    assert response.status_code == 200
    report = LoadTestReport.model_validate(response.json())
    assert report.total == 20
    assert report.succeeded + report.failed + report.unknown_outcome == 20
    lat = report.latency_ms
    assert lat.p50_ms <= lat.p95_ms <= lat.p99_ms <= lat.max_ms
    listed = (await client.get("/api/v1/loadtests", headers=OPS)).json()
    assert listed and listed[0]["id"] == report.id


async def test_source_endpoint_serves_only_the_allowlist(client):
    ok = await client.get("/api/v1/code/execution", headers=ENG)
    assert ok.status_code == 200 and "def execute" in ok.json()["source"]
    for hostile in ["config.py", "secrets", "__init__", "routing_engine.py"]:
        refused = await client.get(f"/api/v1/code/{hostile}", headers=ENG)
        assert refused.status_code == 404
        assert refused.json()["error"]["code"] == "MODULE_NOT_ALLOWED"
    traversal = await client.get("/api/v1/code/..%2Fconfig", headers=ENG)
    assert traversal.status_code == 404, "a path separator never reaches the file system"


async def test_model_catalogue_lists_unconfigured_azure_as_not_routable(client):
    models = {m["id"]: m for m in (await client.get("/api/v1/models", headers=ENG)).json()}
    assert models["azure-standard"]["configured"] is False
    assert models["fx-premium-reasoner"]["configured"] is True


async def test_oversized_prompt_is_refused_without_echoing_it(client):
    response = await client.post(
        "/api/v1/routes", headers=headers(ENG, "k-big"), json={**BODY, "prompt": "P" * 4001}
    )
    assert response.status_code == 422
    assert "PPPP" not in response.text
