"""Route orchestration: scope check, idempotency, routing, bounded execution and persistence.

Order of operations for POST /api/v1/routes:
1. The body's tenant and caller must equal the authenticated principal. Model output never supplies
   identity, and a mismatch is refused before any work starts.
2. Idempotency: the same key with the same fingerprint replays the stored record. The same key with a
   different body is a conflict. A record left in progress past the staleness window is closed as an
   unknown outcome, never as success.
3. The in-progress record is written before any model call, so a crash leaves evidence behind.
4. The routing engine decides, then the executor runs the bounded fallback chain.
5. The final record is written and returned with its decision, attempts, usage and error.
"""

import hashlib
import json
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy.exc import IntegrityError

from .config import Settings
from .contracts import (
    ErrorInfo,
    LoadTestReport,
    LoadTestRequest,
    ModelSpec,
    Principal,
    RouteRecord,
    RouteRequest,
    RoutingDecision,
)
from .errors import DomainError
from .execution import execute
from .loadtest import runner, scenario
from .providers.base import ModelAdapter
from .routing import decide
from .store import Store
from .telemetry import attempts, fallback_attempts, loadtests, policy_denials, route_latency, routes, tracer


def fingerprint_of(request: RouteRequest) -> str:
    canonical = json.dumps(request.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def ensure_scope(principal: Principal, request: RouteRequest) -> None:
    if request.tenant_id != principal.tenant_id or request.caller_id != principal.caller_id:
        raise DomainError(403, "SCOPE_MISMATCH", "Tenant and caller must match the credential")


class RouteService:
    def __init__(
        self,
        settings: Settings,
        store: Store,
        catalog: list[ModelSpec],
        adapters: dict[str, ModelAdapter],
    ):
        self._settings = settings
        self._store = store
        self._catalog = catalog
        self._adapters = adapters
        self._specs = {spec.id: spec for spec in catalog}

    @property
    def catalog(self) -> list[ModelSpec]:
        return self._catalog

    def preview(self, principal: Principal, request: RouteRequest) -> RoutingDecision:
        ensure_scope(principal, request)
        with tracer.start_as_current_span("route.preview"):
            return decide(request.policy, self._catalog)

    async def route(
        self, principal: Principal, request: RouteRequest, idempotency_key: str, request_id: str
    ) -> RouteRecord:
        ensure_scope(principal, request)
        fingerprint = fingerprint_of(request)
        existing = await self._store.get_route_by_key(principal.tenant_id, idempotency_key)
        if existing is not None:
            return await self._replay(existing, fingerprint)

        route_id = str(uuid4())
        pending = RouteRecord(
            id=route_id, tenant_id=principal.tenant_id, caller_id=principal.caller_id,
            purpose=request.purpose, idempotency_key=idempotency_key, status="in_progress",
            strategy=request.policy.strategy, deadline_ms=request.deadline_ms,
            max_fallbacks=request.max_fallbacks, scenario=request.scenario, decision=None,
            chosen_model=None, output=None, attempts=[], usage=None, latency_ms=None, error=None,
            request_fingerprint=fingerprint, request_id=request_id, trace_id=uuid4().hex,
            created_at=datetime.now(UTC), completed_at=None,
        )
        try:
            await self._store.insert_route(
                route_id, principal.tenant_id, idempotency_key, fingerprint,
                pending.model_dump(mode="json"),
            )
        except IntegrityError as exc:
            raise DomainError(409, "REQUEST_IN_PROGRESS", "Another request with this key is being processed") from exc

        with tracer.start_as_current_span("route.decide"):
            decision = decide(request.policy, self._catalog)
        with tracer.start_as_current_span("route.execute") as span:
            span.set_attribute("route.chosen", decision.chosen or "none")
            started = datetime.now(UTC)
            result = await execute(request, decision, self._adapters, self._specs)
        for item in result.attempts:
            attempts.labels(model=item.model_id, outcome=item.outcome).inc()
            if item.number > 1:
                fallback_attempts.labels(model=item.model_id).inc()
        if result.chosen_model is None and decision.chosen is None:
            policy_denials.labels(strategy=request.policy.strategy).inc()
        route_latency.labels(strategy=request.policy.strategy).observe((datetime.now(UTC) - started).total_seconds())

        final = pending.model_copy(update={
            "status": result.status, "decision": decision, "chosen_model": result.chosen_model,
            "output": result.output, "attempts": result.attempts, "usage": result.usage,
            "latency_ms": result.latency_ms, "error": result.error, "completed_at": datetime.now(UTC),
        })
        await self._store.update_route(route_id, final.model_dump(mode="json"))
        routes.labels(strategy=request.policy.strategy, status=final.status).inc()
        return final

    async def _replay(self, existing: dict, fingerprint: str) -> RouteRecord:
        if existing["fingerprint"] != fingerprint:
            raise DomainError(409, "IDEMPOTENCY_KEY_REUSED", "Idempotency-Key was already used for a different request")
        if existing["status"] != "in_progress":
            return RouteRecord.model_validate(existing["record"])
        age = (datetime.now(UTC) - existing["created_at"]).total_seconds()
        if age < self._settings.stale_after_seconds:
            raise DomainError(409, "REQUEST_IN_PROGRESS", "Another request with this key is being processed")
        record = RouteRecord.model_validate(existing["record"])
        interrupted = record.model_copy(update={
            "status": "unknown_outcome",
            "error": ErrorInfo(
                category="unknown_remote_outcome", code="ROUTE_INTERRUPTED",
                message="The route was interrupted before completion. Its outcome is unknown and it was not retried.",
                retryable=False,
            ),
            "completed_at": datetime.now(UTC),
        })
        await self._store.update_route(record.id, interrupted.model_dump(mode="json"))
        return interrupted

    async def get_route(self, principal: Principal, route_id: str) -> RouteRecord:
        record = await self._store.get_route(principal.tenant_id, route_id)
        if record is None:
            raise DomainError(404, "ROUTE_NOT_FOUND", "No route with this id exists for this tenant")
        return RouteRecord.model_validate(record)

    async def list_routes(self, principal: Principal) -> list[RouteRecord]:
        return [RouteRecord.model_validate(item) for item in await self._store.list_routes(principal.tenant_id)]

    async def run_loadtest(self, principal: Principal, request: LoadTestRequest) -> LoadTestReport:
        if principal.role != "operator":
            raise DomainError(403, "ROLE_REQUIRED", "Load tests require the operator role")
        payloads = scenario.build_requests(request.requests, request.seed, principal.tenant_id, principal.caller_id)

        async def send(payload: dict) -> runner.Sample:
            route_request = RouteRequest.model_validate(payload)
            started = datetime.now(UTC)
            try:
                record = await self.route(principal, route_request, f"lt-{uuid4().hex}", f"lt-{uuid4().hex[:12]}")
                outcome = record.status
                model = record.chosen_model
            except DomainError:
                outcome, model = "failed", None
            elapsed = (datetime.now(UTC) - started).total_seconds() * 1000
            return runner.Sample(
                latency_ms=elapsed, outcome=outcome, strategy=route_request.policy.strategy, model=model
            )

        with tracer.start_as_current_span("loadtest.run"):
            report = await runner.run_load_test(
                payloads, send, concurrency=request.concurrency, seed=request.seed, mode="in_process"
            )
        loadtests.labels(mode="in_process").inc()
        await self._store.save_loadtest(report.id, principal.tenant_id, report.model_dump(mode="json"))
        return report

    async def list_loadtests(self, principal: Principal) -> list[LoadTestReport]:
        return [LoadTestReport.model_validate(item) for item in await self._store.list_loadtests(principal.tenant_id)]
