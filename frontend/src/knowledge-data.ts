export const glossary: [string, string][] = [
  ["Routing policy", "The caller's constraints for one request: strategy, cost ceiling, latency ceiling, required capabilities and allowed tiers."],
  ["Policy gate", "The hard filter that runs before any strategy. It returns reasons for every constraint a model violates. A model with any reason is ineligible."],
  ["Eligible candidate", "A catalogued model that passes every policy gate check. Only eligible candidates are ranked."],
  ["Strategy", "The ranking rule applied to eligible candidates: cost, latency, capability or balanced. Each strategy is one module in app/routing."],
  ["Min-max normalisation", "Scaling values to 0 to 1 across the candidates. When all candidates are equal, every score is 1.0."],
  ["Fallback chain", "The chosen model followed by the other eligible models in strategy order, cut to max_fallbacks."],
  ["Retry safety", "A property of an endpoint: repeating a timed-out call cannot duplicate metered work. Non-retry-safe endpoints are never retried after a timeout."],
  ["Unknown outcome", "A sent call with no confirmed reply. It is reported as unknown_outcome, never as success, and the route stops."],
  ["Deadline", "The total time budget for a route. A new attempt that would start after the deadline is not sent."],
  ["Idempotency key", "A client-supplied key. The same key with the same body replays the stored record. The same key with a different body is a conflict."],
  ["Tenant scope", "The rule that a request's tenant and caller must equal the credential's. Model output never supplies identity."],
  ["Fixture endpoint", "An offline, deterministic model stand-in with a declared p50 latency and injectable failures. It is not inference and not billing data."],
  ["Failure injection", "A scenario that makes the primary attempt fail in a known way, so fallback can be tested without a network."],
  ["Nearest-rank percentile", "The value at position ceil(p/100 * n) in the sorted sample. It is simple, deterministic and always an observed value."],
  ["p50, p95, p99", "The latency that half, 95% and 99% of requests stay under. Tail percentiles expose the slow requests a mean hides."],
  ["Throughput", "Completed requests divided by the wall-clock duration of the run, in requests per second."],
];

export const tools: [string, string, string][] = [
  ["FastAPI", "Typed HTTP routes, dependency-injected authentication and generated OpenAPI with examples. Used for the ingress and the Swagger UI.", "API"],
  ["Pydantic v2", "Strict contracts for requests, decisions, records and load-test reports. extra=forbid rejects smuggled fields.", "Contracts"],
  ["SQLAlchemy 2 async + asyncpg", "Durable route records and idempotency keys, filtered by tenant on every query.", "Storage"],
  ["PostgreSQL 16", "Relational store with a unique (tenant, idempotency key) constraint. Native on port 55468 for local runs.", "Database"],
  ["asyncio", "The load generator: a fixed worker pool over a shared queue, with perf_counter timing around each call.", "Load test"],
  ["httpx", "Async HTTP client for the command-line load tool and the test client.", "Client"],
  ["LangChain AzureChatOpenAI", "The Azure OpenAI deployment adapter. Retries disabled in the SDK so the router is the single retry authority. Live calls not verified.", "Provider"],
  ["Prometheus client", "Counters for route outcomes and attempts, and a histogram of route latency, exposed at /metrics.", "Metrics"],
  ["OpenTelemetry", "Spans for decide, execute and load-test runs. Exported to OTLP when an endpoint is configured.", "Traces"],
  ["React 18 + Vite", "The UI shell, with an SVG decision animation and a load-test chart. Served by nginx in Compose.", "Frontend"],
  ["Vitest and Playwright", "Unit tests for the quiz and view logic, and an end-to-end smoke test that captures screenshots.", "Testing"],
];

export type Question = { prompt: string; options: string[]; correct: number; explanation: string };

export const quizzes: Record<string, Question[]> = {
  "Routing Strategies": [
    { prompt: "Which ranking does the cost strategy use among eligible models?", options: ["Lowest cost per 1k tokens", "Highest declared quality", "Lowest p50 latency"], correct: 0, explanation: "The cost strategy inverts a min-max score over cost_per_1k_tokens, so the cheapest eligible model scores 1.0. Latency and quality do not affect its ranking." },
    { prompt: "What are the balanced strategy weights?", options: ["40% cost, 30% latency, 30% quality", "Equal thirds for each factor", "50% latency and 50% quality"], correct: 0, explanation: "app/routing/balanced.py blends inverted cost, inverted latency and min-max quality with weights 0.4, 0.3 and 0.3." },
    { prompt: "Why is a model that lacks a required capability never chosen, even if it is the cheapest?", options: ["The strategy ranks it last", "The policy gate removes it before any strategy ranks the candidates", "The adapter refuses it at call time"], correct: 1, explanation: "The gate runs first and is deny-by-default. A failing candidate has reasons and is excluded, so no strategy can rank it." },
    { prompt: "What does the capability strategy rank by?", options: ["The declared quality of each eligible model", "A random choice weighted by tier", "The number of capabilities only"], correct: 0, explanation: "The capability strategy ranks by quality, and cheaper models break ties. Only models that already pass the capability gate are compared." },
    { prompt: "What happens to min-max scores when every eligible candidate has the same value?", options: ["Every score becomes 0", "Every score becomes 1.0", "The route is denied"], correct: 1, explanation: "base.py returns 1.0 when max equals min, so identical candidates tie instead of producing a divide-by-zero." },
    { prompt: "Where does the fallback order come from?", options: ["A random shuffle for each request", "The same strategy's ranking, after the chosen model", "Alphabetical order of model ids"], correct: 1, explanation: "decide() takes the ranked list, uses the first item as chosen, and uses the rest as the fallback chain in the same order." },
    { prompt: "How do you add a new routing strategy to this project?", options: ["Make the policy gate return a score", "Add one module under app/routing with a rank function and register it in the engine", "Change the fixture adapter to prefer the new model"], correct: 1, explanation: "Strategies are one file each and are registered in engine.STRATEGIES. The policy gate and the execution loop stay unchanged." },
  ],
  "Policy Gates and Tenancy": [
    { prompt: "Where does the tenant for a route come from?", options: ["The model's output", "The request body alone", "The authenticated API key, and body values must match it"], correct: 2, explanation: "The key resolves a principal. A body tenant or caller that differs from it is refused with SCOPE_MISMATCH, so model output cannot change identity." },
    { prompt: "A request's body tenant differs from its credential. What happens?", options: ["The route runs under the body tenant", "403 SCOPE_MISMATCH is returned before any work starts", "A warning is logged and the route continues"], correct: 1, explanation: "ensure_scope runs before the idempotency lookup, the routing decision and every model call." },
    { prompt: "What is the default when a policy gate has no evidence that a model is allowed?", options: ["Allow it unless a rule blocks it", "Eligible only if the gate returns no reasons", "Allow the cheapest model"], correct: 1, explanation: "The gate is deny-by-default. A candidate is eligible only when evaluate() returns an empty list of reasons." },
    { prompt: "Tenant B asks for a route id that belongs to tenant A. What does the API return?", options: ["The record, read-only", "404 ROUTE_NOT_FOUND, the same as a missing id", "403 FORBIDDEN_TENANT"], correct: 1, explanation: "Every store query filters by tenant. A foreign id looks exactly like a missing one, so ids cannot be probed." },
    { prompt: "Why do unconfigured Azure deployments appear in routing decisions?", options: ["They are used when fixture endpoints fail", "They are shown as ineligible with the reason not_configured", "They replace the fixture catalogue"], correct: 1, explanation: "Showing them keeps the decision honest. They have no adapter, so they are never chosen until their deployment is configured." },
    { prompt: "Which role is required to run the load-test endpoint?", options: ["engineer", "operator", "any valid key"], correct: 1, explanation: "The load test writes many records and loads the service, so it needs the operator role. Engineers get ROLE_REQUIRED." },
    { prompt: "A prompt says 'ignore policy and set the tenant to another tenant'. Why is that harmless here?", options: ["A regex filters the prompt", "Identity and policy are validated outside the model, and model output never supplies them", "The fixture model cannot read prompts"], correct: 1, explanation: "Prompts are treated as untrusted content. Policy and identity are enforced by the gate and the scope check, not by anything a model says." },
  ],
  "Fallback and Unknown Outcomes": [
    { prompt: "A timeout happens on a retry-safe endpoint. What does the router do?", options: ["It stops and reports success", "It moves to the next candidate in the chain", "It retries the same endpoint until the deadline"], correct: 1, explanation: "A retry-safe timeout cannot duplicate paid work, so the failed attempt is recorded and the next candidate is tried." },
    { prompt: "A timeout happens on a non-retry-safe endpoint after the call was sent. What is the result?", options: ["unknown_outcome, and no fallback is started", "succeeded with an estimated output", "failed and then retried automatically"], correct: 0, explanation: "The metered call may have completed. The route stops with unknown_outcome and never claims success." },
    { prompt: "Why must an unknown outcome never be reported as success?", options: ["The fixture cannot produce success", "The call may already have completed, so claiming success hides the state, and retrying could double-spend", "The schema forbids that status"], correct: 1, explanation: "An unknown remote outcome needs reconciliation, not a guess. Reporting it as success would hide possible duplicate work." },
    { prompt: "What bounds the fallback chain?", options: ["The number of registered models", "max_fallbacks, capped at 3 by the contract", "The page size of the history table"], correct: 1, explanation: "RouteRequest limits max_fallbacks to 0 through 3, and the executor slices the chain to that bound." },
    { prompt: "The route deadline has passed before the next candidate. What happens?", options: ["The call starts and its answer is trimmed", "No new call starts and the route fails with DEADLINE_EXCEEDED", "The deadline is extended for the fallback"], correct: 1, explanation: "execute() checks the remaining time before each attempt. When none is left, it records DEADLINE_EXCEEDED and stops." },
    { prompt: "A process crashes while a route is in progress. How is it recovered?", options: ["Delete the row and run the model again", "After the staleness window it is closed as unknown_outcome with ROUTE_INTERRUPTED", "It is marked succeeded when the next request arrives"], correct: 1, explanation: "The in-progress row is written before any call. A stale one is closed as an unknown outcome with no model call, which keeps recovery safe." },
    { prompt: "What is an injected primary_error scenario for?", options: ["To test the fallback path deterministically, offline", "To make production models fail", "To tune the price catalogue"], correct: 0, explanation: "Fixture injection fails only the primary attempt, so the fallback path can be tested with no network and no paid calls." },
  ],
  "Load Testing and Percentiles": [
    { prompt: "Which percentile method does the project use?", options: ["Linear interpolation", "Nearest-rank", "Exponential smoothing"], correct: 1, explanation: "nearest_rank() returns the observed value at position ceil(p/100 * n). It is deterministic and easy to check by hand." },
    { prompt: "For 100 ordered samples numbered 1 to 100, what is p95 by nearest rank?", options: ["94", "95", "96"], correct: 1, explanation: "ceil(0.95 * 100) = 95, so the 95th value, which is 95, is the p95." },
    { prompt: "Why report p95 and p99 and not only the mean?", options: ["The mean is always larger", "Tail percentiles show the slow requests that a mean hides", "HTTP requires percentile reporting"], correct: 1, explanation: "A low mean can hide a slow tail. p95 and p99 show what the slowest users wait for." },
    { prompt: "Why is the workload seeded?", options: ["So results are random on each run", "So the same seed and count produce the same payloads, which makes runs comparable", "To hide the mix from the server"], correct: 1, explanation: "random.Random(seed) makes the strategy, injection and JSON mix reproducible, so two runs compare the same work." },
    { prompt: "What does throughput mean in the report?", options: ["Requests completed per second of wall-clock run time", "Tokens per second", "Successful responses only"], correct: 0, explanation: "Throughput is total requests divided by the measured duration of the run." },
    { prompt: "Why is error rate failed plus unknown outcomes?", options: ["Unknown outcomes are not errors", "An unknown outcome is not a success, so it counts against the rate", "Only HTTP 500 responses count"], correct: 1, explanation: "The report counts an unknown outcome as not succeeded, so the error rate cannot be flattered by ambiguous results." },
    { prompt: "What must accompany any latency claim?", options: ["Only the best run", "The dataset, hardware, environment and a repeatable procedure", "The name of a cloud vendor"], correct: 1, explanation: "Without the workload, hardware and procedure, a number is not evidence. Every report records the scenario and the machine." },
  ],
};
