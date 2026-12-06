# P44 Model Router and Load Test

## Run with Docker Compose (primary path)

```bash
cp .env.example .env
# Put random values in .env (never commit it):
#   P44_API_KEY=$(openssl rand -hex 32)   POSTGRES_PASSWORD=$(openssl rand -hex 16)
docker compose up --build -d
curl -s http://127.0.0.1:5244/health/ready        # expect {"status":"ready",...}
open http://127.0.0.1:5244                         # paste P44_API_KEY into Connect
```

Compose publishes only the UI on `127.0.0.1:5244`. The API and PostgreSQL stay inside the Compose network.
The UI proxies `/api`, `/health`, `/openapi.json` and `/docs` to the API.

> **Verification status:** current fixture container evidence and its limits are in
> [docs/verification.md](docs/verification.md). The earlier native run remains historical evidence.

Stop with `docker compose down`. Add `-v` to delete the database volume.

## What it does

A request states a purpose, a prompt and a routing policy. The router:

1. **Gates** every catalogued model against hard constraints: configured, tier allowed, required
   capabilities, cost ceiling, latency ceiling. Deny by default.
2. **Ranks** the eligible models with one strategy: `cost`, `latency`, `capability` or `balanced`.
   Each strategy is one file in `backend/app/routing/`.
3. **Executes** the chosen model, then falls back through the same ranking, bounded by `max_fallbacks`
   (0 to 3) and by the route deadline. A timeout on a non-retry-safe endpoint is an **unknown outcome**:
   the route stops and is never reported as success.
4. **Records** the decision, every attempt, usage, error and trace id under a tenant-scoped idempotency key.

The model endpoints are **offline fixtures** by default. Azure OpenAI deployments are configured through
`AZURE_OPENAI_*` settings and the LangChain adapter, but **live Azure was not verified**.

### Screenshots

| Route workbench (decision, fallback chain, evidence) | Load test (p50, p95, p99 and throughput) |
| --- | --- |
| ![Route workbench](docs/screenshots/route-workbench.png) | ![Load test lab](docs/screenshots/load-test.png) |

| Knowledge Base: About | Code Explained | API Explorer | Check My Understanding |
| --- | --- | --- | --- |
| ![About](docs/screenshots/knowledge-base.png) | ![Code](docs/screenshots/code-explained.png) | ![API](docs/screenshots/api-explorer.png) | ![Quiz](docs/screenshots/understanding.png) |

Phone width: ![Mobile](docs/screenshots/mobile.png)

## Load-test evidence

Measured on this machine with `backend/app/loadtest` (HTTP mode, client and server on the same host,
one uvicorn worker, PostgreSQL 17 on the same host, `FIXTURE_TIME_SCALE=1.0`, so fixture endpoints
really wait their declared p50). Workload `routing-mix-v1`, seed 7, 500 requests each.

| Concurrency | p50 | p95 | p99 | Throughput | Succeeded / failed / unknown |
| --- | --- | --- | --- | --- | --- |
| 8  | 73.3 ms  | 910.1 ms | 912.8 ms | 30.2 req/s  | 497 / 0 / 3 |
| 32 | 133.7 ms | 912.4 ms | 929.0 ms | 103.3 req/s | 497 / 0 / 3 |

Hardware: Apple M4 Pro, 14 logical CPUs, 24 GB RAM, macOS (Darwin 27.2), Python 3.14.7.
Raw reports: `eval/loadtest-http-c8.json` and `eval/loadtest-http-c32.json`. The p95 and p99 values
come from requests that the capability policy routed to `fx-premium-reasoner` (declared p50 900 ms).
The 3 unknown outcomes per run are consistent with injected primary timeouts that landed on that
non-retry-safe model. The report does not store per-request scenarios, so this is inferred, not recorded.
These numbers describe this fixture catalogue on this machine. They are not model benchmarks.

## Architecture

```text
client --X-API-Key--> FastAPI (auth, scope check, idempotency)
                         |
                         v
                  routing/engine.decide
                  policy.evaluate  (deny by default)
                  strategy.rank    (cost | latency | capability | balanced)
                         |
                         v
                  execution.execute  (deadline, bounded fallback, unknown outcome)
                         |
                  adapters: fixture (offline) | azure_openai (configured only)
                         |
                         v
                  PostgreSQL: route_records, loadtest_reports (tenant-filtered)
```

`docs/architecture.md` has the module map. `docs/ADR/0001-policy-before-ranking.md` records the key decision.
`security/threat-model.md` covers STRIDE and residual risks.

## API

- OpenAPI: `http://127.0.0.1:5244/openapi.json` (through the UI proxy) and `api/openapi.json` in this repo.
- Swagger: `/docs`. The UI's **API Explorer** lists every operation.
- Key routes: `POST /api/v1/routing/preview`, `POST /api/v1/routes` (needs `Idempotency-Key`),
  `GET /api/v1/routes/{id}`, `POST /api/v1/loadtests` (operator role), `GET /health/ready`, `GET /metrics`.
- Errors use `{"error": {"code", "message"}, "request_id"}`. The taxonomy is at `GET /api/v1/taxonomy`.

## Local run without Docker (what was verified)

Prerequisites: Python 3.11+, Node 22+, PostgreSQL 16 or 17 (TCP), and a random key in `.env`.

```bash
# 1. Backend
cd backend
python3 -m venv .venv && .venv/bin/pip install -e '.[test]'
export DATABASE_URL="postgresql+asyncpg://p44:<password>@127.0.0.1:55468/p44"
export AUTH_KEYS='{"<P44_API_KEY>":{"tenant_id":"learning-lab","caller_id":"local-engineer","role":"operator"}}'
.venv/bin/python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8244

# 2. UI (from frontend/, after npm ci)
P44_API_URL=http://127.0.0.1:8244 node node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 5244
```

Use `python -m` and `node node_modules/...` directly. The workspace path used for verification contains a
colon, which breaks `PYTHONPATH` and the jsdom and Vite tooling. Run Vitest from a colon-free copy.

## Tests

```bash
# Backend: unit, contract, routing, fallback, load-test schema, and API (needs PostgreSQL)
cd backend && TEST_DATABASE_URL="postgresql+asyncpg://p44:<password>@127.0.0.1:55468/p44_test" .venv/bin/python -m pytest -q
# Frontend: typecheck, unit tests, production build
cd frontend && node node_modules/typescript/bin/tsc --noEmit && node node_modules/vitest/vitest.mjs run && npm run build
# End-to-end and screenshots (needs the API and UI running and P44_API_KEY exported)
cd frontend && P44_API_KEY=... node node_modules/@playwright/test/cli.js test
```

`TEST_DATABASE_URL` must name a database whose name starts with `p44_test`. The database tests refuse any other name.

## Load test

```bash
export P44_API_KEY=...          # read from the environment, never from argv
cd backend && .venv/bin/python -m app.loadtest --url http://127.0.0.1:8244 --requests 500 --concurrency 8 --seed 7 --out ../eval/run.json
```

Or use the UI's **Load Test Lab**, which runs the same workload in process (operator role, up to 1000 requests).
The load generator is a small **asyncio** worker pool, not Locust. It adds no dependency, and both modes
share one report schema. Percentiles are nearest-rank over the measured samples.

## Security

- Tenant and caller come only from the API key. A body that disagrees gets `403 SCOPE_MISMATCH` before any work.
- Cross-tenant ids return `404`, the same as a missing id.
- Load tests need the `operator` role.
- Prompts are untrusted. Policy and identity are enforced outside the model.
- The source explainer serves only an allowlist of modules. Path separators are rejected.
- Secrets live in `.env` (gitignored) or the environment. `.env.example` holds placeholders only.

## Troubleshooting

- **`/health/ready` returns 503:** the database is not reachable. Check `DATABASE_URL` and that PostgreSQL listens on the host and port in it.
- **`AUTH_KEYS` errors at start-up:** every key must be at least 32 characters and must not start with `replace-`.
- **401 in the UI:** paste the same `P44_API_KEY` that the API was started with.
- **409 `IDEMPOTENCY_KEY_REUSED`:** the key was reused with a different body. Generate a new key.
- **409 `REQUEST_IN_PROGRESS`:** an earlier request with the same key is running, or crashed less than 150 s ago.
- **Azure entries show `not configured`:** set `AZURE_OPENAI_ENDPOINT` and the deployment name. Live calls are not verified.
- **Vitest fails with jsdom or Vite errors:** the path contains a colon. Run from a colon-free copy.
- **Load test returns `403 ROLE_REQUIRED`:** use an operator key.

## Known limitations and deferred controls

- Current fixture Compose evidence is in [docs/verification.md](docs/verification.md). The Azure Bicep template was not compiled or deployed; clean-checkout and hosted CI remain unverified.
- Live Azure OpenAI was not verified. The fixture endpoints are deterministic and their prices are illustrative.
- Fault injection applies only to fixture endpoints. Azure entries ignore the `scenario` field.
- Traces are emitted with OpenTelemetry but no collector was run, so trace queries were not verified.
- No rate limiting, quota, or per-tenant budget enforcement. No retention or deletion job for route records.
- No circuit breaker. Fallback is bounded per request, not across requests.
- The load test runs in one process on one machine. Numbers are not portable to other hardware.
- Not production-certified. This is a learning project.

## Layout

```text
backend/app/        contracts, config, catalog, errors, execution, service, store, main
backend/app/routing one file per strategy (cost, latency, capability, balanced), policy gate, engine
backend/app/providers fixture and Azure OpenAI adapters behind one interface
backend/app/loadtest scenario (routing-mix-v1) and asyncio runner, with the HTTP command-line tool
backend/tests/      unit (routing, execution, contracts, load test) and API tests (PostgreSQL)
frontend/src/       shell, Knowledge Base, quiz, animated decision, load-test chart
frontend/e2e/       Playwright smoke test that captures docs/screenshots
api/openapi.json    exported from the running API
eval/               load-test reports from real runs
deploy/             init.sql and the Azure Bicep template (not verified)
docs/               architecture, verification, ADR and screenshots
security/           threat model
```

<!-- COMPOSE_CI:START -->
## Portable Compose CI

The [Compose CI workflow](.github/workflows/compose-ci.yml) runs on pull requests,
pushes to `main`/`master`, and manual dispatch. It builds images, executes backend
and frontend tests, starts a fresh fixture stack, and checks readiness, OpenAPI
and Swagger through the UI proxy.
This project also runs Playwright scenarios; install frontend dependencies and Chromium before running locally.

Run the same checks from this project directory:

```bash
python3 .github/scripts/compose_ci.py --project-id p44 --browser
```

CI generates temporary credentials from `.env.example`; it does not read or
overwrite your `.env`. It removes only its own temporary Compose stack and volumes.
Safe summaries, redacted logs and available browser screenshots are written to
`ci-artifacts/` (git-ignored). No Azure credentials or paid model calls are required.

Workflow presence/configuration validation is not a hosted CI success claim,
live Azure verification or production certification.
<!-- COMPOSE_CI:END -->
