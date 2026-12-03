# Threat model (STRIDE)

Scope: the P44 API, its PostgreSQL store, and the fixture or Azure model endpoints. Assets: route records (prompts and outputs),
tenant isolation, the API key, and the integrity of routing decisions.

| Threat | Example | Control | Residual risk |
| --- | --- | --- | --- |
| Spoofing | A caller sends another tenant's id in the body | Identity comes only from the key. Body mismatch is `403 SCOPE_MISMATCH` | A leaked key gives full access to its tenant |
| Tampering | A prompt tells the model to change policy or tenant | Policy and identity are outside the model. Model output never sets them | Output text is untrusted and is returned as data |
| Repudiation | A route is disputed later | Each route stores decision, attempts, usage, request fingerprint and trace id | Logs are not yet exported to an immutable store |
| Information disclosure | Cross-tenant route read; error text leaking a prompt | Tenant-filtered queries return 404 for foreign ids. Error messages are fixed strings. Source allowlist | Route records keep prompts and outputs indefinitely (no retention job) |
| Denial of service | Very large or very many requests | Prompt limit 4000 characters, requests capped at 1000 per load test, concurrency capped at 64, fallback capped at 3 | No rate limiting or per-tenant quota |
| Elevation of privilege | An engineer runs the load test | Load tests need the operator role (`403 ROLE_REQUIRED`) | Roles are static per key |
| Duplicate execution | A client retries a timed-out POST | Idempotency key. Non-retry-safe timeouts are `unknown_outcome` and never retried | An unknown outcome needs manual reconciliation |
| Path traversal in the source explainer | `/api/v1/code/..%2Fconfig` | Allowlist of module keys. No path is built from input | None known |

Human intervention: an operator reviews `unknown_outcome` routes and reconciles them with the provider's billing before any retry.
