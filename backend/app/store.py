"""Durable route records, tenant-scoped idempotency keys and load-test reports.

Every query is filtered by tenant_id taken from the authenticated principal. A record that belongs
to another tenant is indistinguishable from a missing record, so ids cannot be probed.
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, String, UniqueConstraint, func, select, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class RouteRow(Base):
    __tablename__ = "route_records"
    __table_args__ = (UniqueConstraint("tenant_id", "idempotency_key", name="uq_route_idempotency"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(80), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128))
    fingerprint: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(24))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    record: Mapped[dict[str, Any]] = mapped_column(JSONB)


class LoadTestRow(Base):
    __tablename__ = "loadtest_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(80), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    record: Mapped[dict[str, Any]] = mapped_column(JSONB)


class Store:
    def __init__(self, engine: AsyncEngine):
        self._engine = engine
        self._sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def create_schema(self) -> None:
        async with self._engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def ping(self) -> bool:
        async with self._sessions() as session:
            await session.execute(text("SELECT 1"))
        return True

    async def get_route_by_key(self, tenant_id: str, key: str) -> dict[str, Any] | None:
        async with self._sessions() as session:
            row = (await session.execute(
                select(RouteRow).where(RouteRow.tenant_id == tenant_id, RouteRow.idempotency_key == key)
            )).scalar_one_or_none()
            return _route_dict(row)

    async def insert_route(self, row_id: str, tenant_id: str, key: str, fingerprint: str, record: dict) -> None:
        async with self._sessions() as session:
            session.add(RouteRow(
                id=row_id, tenant_id=tenant_id, idempotency_key=key, fingerprint=fingerprint,
                status=record["status"], record=record,
            ))
            await session.commit()

    async def update_route(self, row_id: str, record: dict) -> None:
        async with self._sessions() as session:
            row = await session.get(RouteRow, row_id)
            if row is None:
                raise LookupError(row_id)
            row.status = record["status"]
            row.record = record
            await session.commit()

    async def get_route(self, tenant_id: str, row_id: str) -> dict[str, Any] | None:
        async with self._sessions() as session:
            row = (await session.execute(
                select(RouteRow).where(RouteRow.tenant_id == tenant_id, RouteRow.id == row_id)
            )).scalar_one_or_none()
            return row.record if row else None

    async def list_routes(self, tenant_id: str, limit: int = 50) -> list[dict[str, Any]]:
        async with self._sessions() as session:
            rows = (await session.execute(
                select(RouteRow).where(RouteRow.tenant_id == tenant_id)
                .order_by(RouteRow.created_at.desc()).limit(limit)
            )).scalars().all()
            return [row.record for row in rows]

    async def count_routes(self, tenant_id: str) -> int:
        async with self._sessions() as session:
            return int((await session.execute(
                select(func.count()).select_from(RouteRow).where(RouteRow.tenant_id == tenant_id)
            )).scalar_one())

    async def save_loadtest(self, row_id: str, tenant_id: str, record: dict[str, Any]) -> None:
        async with self._sessions() as session:
            session.add(LoadTestRow(id=row_id, tenant_id=tenant_id, record=record))
            await session.commit()

    async def list_loadtests(self, tenant_id: str, limit: int = 10) -> list[dict[str, Any]]:
        async with self._sessions() as session:
            rows = (await session.execute(
                select(LoadTestRow).where(LoadTestRow.tenant_id == tenant_id)
                .order_by(LoadTestRow.created_at.desc()).limit(limit)
            )).scalars().all()
            return [row.record for row in rows]


def _route_dict(row: RouteRow | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "fingerprint": row.fingerprint,
        "status": row.status,
        "created_at": row.created_at,
        "record": row.record,
    }
