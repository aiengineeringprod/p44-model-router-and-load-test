-- Schema of record for P44. The API also runs an idempotent create_all at start-up, so this file
-- and backend/app/store.py must stay equivalent.
CREATE TABLE IF NOT EXISTS route_records (
    id              VARCHAR(36) PRIMARY KEY,
    tenant_id       VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    fingerprint     VARCHAR(64) NOT NULL,
    status          VARCHAR(24) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    record          JSONB NOT NULL,
    CONSTRAINT uq_route_idempotency UNIQUE (tenant_id, idempotency_key)
);
CREATE INDEX IF NOT EXISTS ix_route_records_tenant_id ON route_records (tenant_id);

CREATE TABLE IF NOT EXISTS loadtest_reports (
    id         VARCHAR(36) PRIMARY KEY,
    tenant_id  VARCHAR(80) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    record     JSONB NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_loadtest_reports_tenant_id ON loadtest_reports (tenant_id);
