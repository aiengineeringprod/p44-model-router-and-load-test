"""Shared fixtures. Database tests need TEST_DATABASE_URL pointing at a database named p44_test*."""

import os

import httpx
import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings
from app.contracts import Principal
from app.main import create_app
from app.store import Base

ENGINEER_KEY = "engineer-test-key-0123456789abcdefghij"
OPERATOR_KEY = "operator-test-key-0123456789abcdefghij"
OTHER_TENANT_KEY = "other-tenant-test-key-0123456789abcdefg"
LEARNING_LAB = {"tenant_id": "learning-lab", "caller_id": "local-engineer"}


def make_settings(database_url: str) -> Settings:
    return Settings(
        database_url=database_url,
        auth_keys={
            ENGINEER_KEY: Principal(tenant_id="learning-lab", caller_id="local-engineer", role="engineer"),
            OPERATOR_KEY: Principal(tenant_id="learning-lab", caller_id="local-engineer", role="operator"),
            OTHER_TENANT_KEY: Principal(tenant_id="tenant-b", caller_id="other-engineer", role="engineer"),
        },
        fixture_time_scale=0.0,
        stale_after_seconds=150.0,
    )


@pytest.fixture
def db_url() -> str:
    url = os.getenv("TEST_DATABASE_URL", "")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    if "p44_test" not in url:
        raise RuntimeError("Refusing to run database tests against a database that is not p44_test*")
    return url


@pytest.fixture
async def client(db_url: str):
    """An HTTP client bound to a fresh schema. The lifespan runs, so the real startup path is tested."""
    admin = create_async_engine(db_url)
    async with admin.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
    await admin.dispose()
    app = create_app(make_settings(db_url))
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            yield http
