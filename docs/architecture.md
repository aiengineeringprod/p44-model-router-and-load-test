# Architecture

## Request path

1. **Ingress** (`main.py`): `X-API-Key` resolves to a principal. Tenant and caller in the body must equal the principal's (`service.ensure_scope`). Errors use the shared envelope.
2. **Idempotency** (`service.py`): `(tenant, Idempotency-Key)` is unique in `route_records`. Same key and same fingerprint replays the stored record. Same key and different body is `409`. A row still in progress after `stale_after_seconds` is closed as `unknown_outcome` with `ROUTE_INTERRUPTED`, without calling a model.
3. **Persist first** (`service.py`, `store.py`): the in-progress record is written before any model call.
4. **Policy gate** (`routing/policy.py`): every catalogue entry gets a list of reasons. An empty list means eligible. Reasons cover configuration, tier, capabilities, cost ceiling and latency ceiling.
5. **Strategy** (`routing/cost.py`, `latency.py`, `capability.py`, `balanced.py`): ranks eligible entries only. `routing/engine.py` registers them and produces the decision: chosen model, ordered fallbacks and per-candidate scores.
6. **Execution** (`execution.py`): one attempt per candidate, in order, within `max_fallbacks` and the route deadline. Retry-safe timeouts and retryable errors fall through. A non-retry-safe timeout stops the route as an unknown outcome.
7. **Record** (`service.py`): the final record stores the decision, attempts, usage, error and trace id. Metrics are updated.

## Adapters

`providers/base.py` defines `ModelAdapter.complete(prompt, scenario, attempt)`. `providers/fixture.py` waits the
declared p50 (scaled by `FIXTURE_TIME_SCALE`) and injects failures on the primary attempt. `providers/azure_openai.py`
builds a LangChain `AzureChatOpenAI` client with SDK retries disabled, and is created only for configured deployments.

## Load test

`loadtest/scenario.py` defines `routing-mix-v1`: a seeded payload generator with a strategy mix, a JSON requirement share and an injection mix.
`loadtest/runner.py` is the asyncio worker pool and the nearest-rank report builder. The API (in process) and `python -m app.loadtest` (HTTP) share it.

## Data

- `route_records(id, tenant_id, idempotency_key, fingerprint, status, created_at, record JSONB)`, unique on `(tenant_id, idempotency_key)`.
- `loadtest_reports(id, tenant_id, created_at, record JSONB)`.
- Every query filters on `tenant_id` from the principal.
