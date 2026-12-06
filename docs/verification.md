# Verification

## Current fixture container release (2026-12-06)

The isolated Compose runner passed configuration, image builds, service readiness,
HTTP/OpenAPI/Swagger smoke checks, **84 backend, 13 frontend and 4 browser tests**,
with no skips and successful owned-stack cleanup. Seven working README-linked
captures were refreshed. Browser tests check routing evidence, a fixture load
report for **50 requests at concurrency 4**, percentile/throughput presentation,
live source/API content, quiz grading and the existing 2px mobile overflow limit.

Evidence: [`results.json`](../../../quality/ci-checks/p44-browser-release/results.json).
Repeat from the project root:

```bash
python3 .github/scripts/compose_ci.py --project-id p44 --browser
```

This is source-fingerprinted fixture worktree evidence using temporary credentials
and databases. The small fixture sample is not a production capacity or latency
claim. Clean-checkout reproduction, hosted Actions, live Azure model routing,
collector delivery and independent acceptance remain unverified. Existing
databases were preserved.

## Historical native verification

Verified on macOS (Darwin 27.2, Apple M4 Pro, 14 logical CPUs, 24 GB RAM) with Python 3.14.7, Node 26, native
PostgreSQL 17 on TCP 55468, uvicorn (one worker) on 127.0.0.1:8244 and the Vite preview server on 127.0.0.1:5244.

## Results

| Check | Command | Result |
| --- | --- | --- |
| Backend unit, contract, routing, fallback, load-test and API tests | `python -m pytest -q` in `backend/`, with `TEST_DATABASE_URL` set | **84 passed, 0 failed** (API 17, contracts 33, execution 12, load test 8, routing 14) |
| Frontend typecheck | `tsc --noEmit` (in a colon-free mirror) | exit 0 |
| Frontend unit tests | `vitest run` (in a colon-free mirror) | **13 passed, 0 failed** in 3 files (quiz 3, format 5, routing view 5) |
| Frontend production build | `npm run build` (in a colon-free mirror) | exit 0 |
| End-to-end and screenshots | Playwright 1.65 with the cached Chromium, against the live stack | **4 passed, 0 failed**; **7 screenshots** in `docs/screenshots/` |
| OpenAPI export | `GET /openapi.json` from the running API | `api/openapi.json`, 12 paths, version 1.0.0 |
| Load tests (HTTP) | `python -m app.loadtest`, 500 requests, seed 7 | concurrency 8 and 32, reports in `eval/` |
| Docker | `timeout 15 docker info` | **Did not respond** (exit 1). Compose was **not run** and the Docker engine was not restarted |

The colon in the workspace path breaks `PYTHONPATH` and Vitest's jsdom suites. Vitest and the Vite build were
therefore run from a colon-free copy in the scratch area. Backend commands run with `python -m` from `backend/`.

## Requirement and acceptance mapping

Functional requirements (PRD section 5):

| Requirement | Evidence (test or check) |
| --- | --- |
| 1. Validated request with tenant, caller, purpose, correlation | `test_contracts.py::test_purpose_length_boundaries`, `test_api.py::test_body_tenant_that_differs_from_the_credential_is_refused_before_any_work`, `X-Request-ID` set in `test_api.py::test_missing_or_wrong_key_is_refused_with_the_error_envelope` |
| 2. Explicit, versioned contracts | `contract_version` and `schema_version` literals: `test_contracts.py::test_minimal_request_is_accepted_with_safe_defaults`, `test_loadtest.py::test_report_round_trips_through_its_json_schema_and_rejects_drift` |
| 3. Validate proposals before use | `test_routing_policies.py::test_policy_reports_every_violated_constraint`, `test_contracts.py::test_cost_ceiling_boundaries`, `test_contracts.py::test_unknown_fields_are_rejected_so_identity_cannot_be_smuggled_in` |
| 4. Deadlines, budgets, retry limits, cancellation | Deadline: `test_execution.py::test_a_passed_deadline_starts_no_new_call`. Retry and fallback bound: `test_execution.py::test_all_candidates_failing_is_bounded_and_reported_as_failed`, `test_max_fallbacks_zero...`. Cancellation: `asyncio.wait_for` cancels the adapter call, not separately tested. **Token budget: not implemented** |
| 5. Persist state for idempotency, recovery, audit | `test_api.py::test_idempotency_replays_the_same_record_and_refuses_a_different_body`, `test_a_stale_in_progress_route_is_closed_as_an_unknown_outcome_never_success` |
| 6. Structured result with status, evidence, error codes | `test_api.py::test_a_route_is_decided_executed_and_returned_with_evidence`, `test_contracts.py::test_taxonomy_covers_every_category_the_prd_names` |
| 7. Health, readiness and metrics | `test_api.py::test_liveness_and_readiness_report_the_database`, `test_metrics_endpoint_is_exposed_in_prometheus_text` |
| 8. Deterministic fixtures and replayable scenarios | `test_loadtest.py::test_workload_is_deterministic_for_a_seed_and_differs_across_seeds`, injection tests in `test_execution.py` |

Acceptance criteria (PRD section 12):

| Criterion | Status and evidence |
| --- | --- |
| Setup and execution from a clean checkout with documented commands | **Partial.** The documented native steps were run in a fresh venv and a fresh UI build. Not re-run from a fresh clone. Compose not run |
| API contracts and configuration are versioned | Met. `contract_version` and `schema_version`, exported OpenAPI |
| At least 10 positive, negative and boundary tests | Met. 33 contract tests, many parametrised at the boundaries |
| Authorisation and tenant isolation tests pass | Met. `test_api.py`: 401 without or with a wrong key, 403 scope mismatch, 403 role for load tests, 404 for a foreign route id, source allowlist |
| Timeout, retry and unknown-outcome behaviour demonstrated | Met. `test_execution.py`: retry-safe timeout falls back, non-retry-safe timeout is `unknown_outcome` with no fallback, deadline stop, stale in-progress recovery |
| Traces and operational metrics are queryable | **Partial.** `/metrics` exposes Prometheus counters and the route histogram. OpenTelemetry spans are emitted, but no collector was run, so trace queries were **not verified** |
| README covers architecture, run, test, security, troubleshooting | Met. Written and reviewed. Compose path documented, not run |
| Known limitations and deferred controls documented | Met. README "Known limitations" section |

## Load-test evidence

| Run | Concurrency | Requests | p50 | p95 | p99 | Throughput | Outcomes (ok / failed / unknown) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `eval/loadtest-http-c8.json` | 8 | 500 | 73.3 ms | 910.1 ms | 912.8 ms | 30.2 req/s | 497 / 0 / 3 |
| `eval/loadtest-http-c32.json` | 32 | 500 | 133.7 ms | 912.4 ms | 929.0 ms | 103.3 req/s | 497 / 0 / 3 |

Hardware: Apple M4 Pro, 14 logical CPUs, 24 GB RAM, macOS. Client, API and PostgreSQL ran on the same host. Fixture
latencies were real waits (`FIXTURE_TIME_SCALE=1.0`). These numbers do not compare with any other machine.

## Not verified

- Docker Compose: `docker compose config --quiet`, `docker compose up --build -d`, and the containerised `/health/ready`. The Docker engine did not respond.
- Live Azure OpenAI calls and managed-identity authentication. Azure is not reachable here.
- The Azure Bicep template (`deploy/azure/main.bicep`): not compiled or deployed.
- OpenTelemetry trace export to a collector, and trace queries.
- The fresh-clone setup path, and the Postgres 16 image used by Compose (native verification used PostgreSQL 17).
- Container test targets (`tests` and `ui-tests` profiles).
- Token budgets. They are not implemented, so they are not verified.
