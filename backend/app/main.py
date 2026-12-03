"""FastAPI application: authentication, routes, error envelope, health, metrics and source allowlist.

Run with: uvicorn app.main:create_app --factory
"""

import hmac
import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy.ext.asyncio import create_async_engine

from .catalog import build_catalog
from .config import Settings
from .contracts import (
    CONTRACT_VERSION,
    LoadTestReport,
    LoadTestRequest,
    ModelSpec,
    Principal,
    RouteRecord,
    RouteRequest,
    RoutingDecision,
    TaxonomyEntry,
)
from .errors import TAXONOMY, DomainError
from .providers import build_adapters
from .routing import describe_strategies
from .service import RouteService
from .store import Store
from .telemetry import configure_tracing

logger = logging.getLogger("p44")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")

SOURCE_MODULES = {
    "contracts": "contracts.py",
    "config": "config.py",
    "errors": "errors.py",
    "catalog": "catalog.py",
    "execution": "execution.py",
    "service": "service.py",
    "store": "store.py",
    "telemetry": "telemetry.py",
    "main": "main.py",
    "routing_base": "routing/base.py",
    "routing_policy": "routing/policy.py",
    "routing_engine": "routing/engine.py",
    "routing_cost": "routing/cost.py",
    "routing_latency": "routing/latency.py",
    "routing_capability": "routing/capability.py",
    "routing_balanced": "routing/balanced.py",
    "providers_base": "providers/base.py",
    "providers_fixture": "providers/fixture.py",
    "providers_azure_openai": "providers/azure_openai.py",
    "loadtest_scenario": "loadtest/scenario.py",
    "loadtest_runner": "loadtest/runner.py",
}

APP_DIR = Path(__file__).resolve().parent


def envelope(request_id: str, code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}, "request_id": request_id}


async def authenticate(request: Request, key: Annotated[str | None, Depends(api_key_header)]) -> Principal:
    if key:
        for configured, principal in request.app.state.settings.auth_keys.items():
            if hmac.compare_digest(key, configured):
                return principal
    raise DomainError(401, "AUTHENTICATION_REQUIRED", "Provide a valid X-API-Key")


Identity = Annotated[Principal, Depends(authenticate)]
IdempotencyKey = Annotated[
    str, Header(alias="Idempotency-Key", min_length=1, max_length=128, pattern=r"^[\w.-]+$",
                description="Client-generated key. Replays with the same body return the stored record.")
]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    engine = create_async_engine(settings.database_url, pool_pre_ping=True, pool_size=10, max_overflow=10)
    store = Store(engine)
    await store.create_schema()
    catalog = build_catalog(settings)
    adapters = build_adapters(catalog, settings)
    app.state.store = store
    app.state.service = RouteService(settings, store, catalog, adapters)
    try:
        yield
    finally:
        await engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    configure_tracing()
    app = FastAPI(
        title="P44 Model Router and Load Test",
        version="1.0.0",
        summary="Policy-gated model routing with fallback, plus an asyncio load generator.",
        description=(
            "Routes a request to one of several model endpoints by cost, latency, capability and policy, "
            "then falls back in a bounded chain. Model endpoints are offline fixtures by default. "
            "Authenticate with X-API-Key. Tenant and caller in a body must match the credential."
        ),
        openapi_tags=[
            {"name": "Health", "description": "Liveness, readiness and Prometheus metrics."},
            {"name": "Session", "description": "Identity resolved from the API key."},
            {"name": "Routing", "description": "Catalogue, strategies, policy preview and route execution."},
            {"name": "Load test", "description": "Declared-workload load runs with p50, p95 and p99 latency."},
            {"name": "Reference", "description": "Error taxonomy and allowlisted source for the Knowledge Base."},
        ],
        lifespan=lifespan,
    )
    app.state.settings = settings or Settings.from_env()
    _register(app)
    return app


def _register(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_context(request: Request, call_next):
        incoming = request.headers.get("X-Request-ID", "")
        request_id = incoming if REQUEST_ID_PATTERN.match(incoming) else uuid4().hex
        request.state.request_id = request_id
        response: Response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError):
        return JSONResponse(status_code=exc.status, content=envelope(request.state.request_id, exc.code, exc.message))

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        fields = sorted({str(error["loc"][-1]) for error in exc.errors() if error.get("loc")})
        message = "Request validation failed" + (f" for: {', '.join(fields)}" if fields else "")
        return JSONResponse(
            status_code=422,
            content=envelope(request.state.request_id, "VALIDATION_FAILED", message),
        )

    @app.get("/health/live", tags=["Health"], summary="Liveness",
             description="The process is up. Does not touch the database.")
    async def live() -> dict:
        return {"status": "alive", "contract_version": CONTRACT_VERSION}

    @app.get("/health/ready", tags=["Health"], summary="Readiness",
             description="Ready when the database answers. Returns 503 otherwise.")
    async def ready(request: Request, response: Response) -> dict:
        store: Store = request.app.state.store
        try:
            await store.ping()
            return {"status": "ready", "checks": {"database": "ok"}}
        except Exception:  # noqa: BLE001 - never echo driver errors to callers
            response.status_code = 503
            return {"status": "unavailable", "checks": {"database": "unavailable"}}

    @app.get("/metrics", tags=["Health"], summary="Prometheus metrics", include_in_schema=True)
    async def metrics() -> Response:
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/api/v1/session", tags=["Session"], summary="Current principal",
             response_model=Principal)
    async def session(identity: Identity) -> Principal:
        return identity

    @app.get("/api/v1/taxonomy", tags=["Reference"], summary="Error taxonomy",
             response_model=list[TaxonomyEntry])
    async def taxonomy(_: Identity) -> list[TaxonomyEntry]:
        return TAXONOMY

    @app.get("/api/v1/strategies", tags=["Routing"], summary="Routing strategies",
             description="One module per strategy under app/routing. Each ranks only eligible models.")
    async def strategies(_: Identity) -> list[dict[str, str]]:
        return describe_strategies()

    @app.get("/api/v1/models", tags=["Routing"], summary="Model catalogue",
             description="Fixture endpoints plus Azure OpenAI deployments. configured=false means not routable here.",
             response_model=list[ModelSpec])
    async def models(request: Request, _: Identity) -> list[ModelSpec]:
        return request.app.state.service.catalog

    @app.post("/api/v1/routing/preview", tags=["Routing"], summary="Preview a routing decision",
              description="Runs the policy gate and the strategy only. Nothing is called or stored.",
              response_model=RoutingDecision)
    async def preview(request: Request, identity: Identity, body: RouteRequest) -> RoutingDecision:
        return request.app.state.service.preview(identity, body)

    @app.post("/api/v1/routes", tags=["Routing"], summary="Route a request",
              description=(
                  "Decides a model, runs the bounded fallback chain, and stores the record. "
                  "Requires Idempotency-Key. Replays with the same body return the stored record. "
                  "A non-retry-safe timeout is reported as unknown_outcome, never as success."
              ),
              response_model=RouteRecord)
    async def route(request: Request, identity: Identity, body: RouteRequest,
                    idempotency_key: IdempotencyKey) -> RouteRecord:
        return await request.app.state.service.route(
            identity, body, idempotency_key, request.state.request_id
        )

    @app.get("/api/v1/routes", tags=["Routing"], summary="List recent routes",
             description="Latest 50 route records for the caller's tenant.", response_model=list[RouteRecord])
    async def list_routes(request: Request, identity: Identity) -> list[RouteRecord]:
        return await request.app.state.service.list_routes(identity)

    @app.get("/api/v1/routes/{route_id}", tags=["Routing"], summary="Get one route",
             description="Returns 404 for ids that belong to another tenant.", response_model=RouteRecord)
    async def get_route(request: Request, identity: Identity, route_id: str) -> RouteRecord:
        return await request.app.state.service.get_route(identity, route_id)

    @app.post("/api/v1/loadtests", tags=["Load test"], summary="Run the declared load test",
              description=(
                  "Operator role only. Runs routing-mix-v1 in process with the requested concurrency and "
                  "returns a p50, p95 and p99 report. Every request is stored like a normal route."
              ),
              response_model=LoadTestReport)
    async def run_loadtest(request: Request, identity: Identity, body: LoadTestRequest) -> LoadTestReport:
        return await request.app.state.service.run_loadtest(identity, body)

    @app.get("/api/v1/loadtests", tags=["Load test"], summary="Recent load-test reports",
             response_model=list[LoadTestReport])
    async def list_loadtests(request: Request, identity: Identity) -> list[LoadTestReport]:
        return await request.app.state.service.list_loadtests(identity)

    @app.get("/api/v1/code/{module}", tags=["Reference"], summary="Allowlisted source module",
             description="Returns one of the allowlisted modules. Configuration and secrets are never exposed.")
    async def code(module: str, _: Identity) -> dict:
        relative = SOURCE_MODULES.get(module)
        if relative is None:
            raise DomainError(404, "MODULE_NOT_ALLOWED", "That module is not in the source allowlist")
        return {"module": module, "path": f"backend/app/{relative}",
                "source": (APP_DIR / relative).read_text(encoding="utf-8")}
