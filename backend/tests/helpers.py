from app.catalog import build_catalog
from app.config import Settings
from app.contracts import ModelSpec, RoutePolicy, RouteRequest

FIXTURE_CATALOG: list[ModelSpec] = build_catalog(
    Settings(database_url="postgresql+asyncpg://unused", fixture_time_scale=0.0)
)


def request_for(policy: RoutePolicy | None = None, **overrides) -> RouteRequest:
    base = {
        "tenant_id": "learning-lab",
        "caller_id": "local-engineer",
        "purpose": "Unit test routing request",
        "prompt": "Explain deadlines for model calls.",
        "policy": policy or RoutePolicy(),
    }
    base.update(overrides)
    return RouteRequest(**base)
