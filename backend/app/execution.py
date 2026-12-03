"""Bounded execution of a routing decision: deadline, fallback chain and unknown-outcome handling.

Rules, applied in order for each candidate in the chain (chosen model, then ordered fallbacks):
1. If the route deadline has passed, stop with DEADLINE_EXCEEDED. No new call is started.
2. Call the adapter with the remaining time as its timeout.
3. A success ends the route.
4. A timeout on a retry-safe endpoint is a failed attempt. The next candidate is tried.
5. A timeout on a non-retry-safe endpoint is an UNKNOWN OUTCOME. The call may have been metered, so
   the route stops and is never reported as success. No fallback is started.
6. Any other failure is a failed attempt. It falls back only if the error is retryable.
7. The chain length is bounded by max_fallbacks, so the route cannot fan out.
"""

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass

from .contracts import Attempt, ErrorInfo, ModelSpec, RouteRequest, RouteStatus, RoutingDecision, Usage
from .errors import ProviderError
from .providers.base import ModelAdapter

NO_ELIGIBLE = "NO_ELIGIBLE_MODEL"


@dataclass
class Execution:
    status: RouteStatus
    chosen_model: str | None
    output: str | None
    attempts: list[Attempt]
    usage: Usage | None
    latency_ms: float
    error: ErrorInfo | None


def estimate_input_tokens(prompt: str) -> int:
    return max(1, len(prompt) // 4)


def usage_for(spec: ModelSpec, prompt: str, output_tokens: int) -> Usage:
    input_tokens = estimate_input_tokens(prompt)
    total = input_tokens + output_tokens
    return Usage(
        estimated_input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total,
        estimated_cost_usd=round(total / 1000 * spec.cost_per_1k_tokens, 8),
    )


async def execute(
    request: RouteRequest,
    decision: RoutingDecision,
    adapters: dict[str, ModelAdapter],
    specs: dict[str, ModelSpec],
    clock: Callable[[], float] = time.perf_counter,
) -> Execution:
    started = clock()
    deadline = started + request.deadline_ms / 1000
    attempts: list[Attempt] = []

    def elapsed_ms() -> float:
        return round((clock() - started) * 1000, 3)

    if decision.chosen is None:
        return Execution(
            "failed", None, None, [], None, elapsed_ms(),
            ErrorInfo(
                category="policy_denied", code=NO_ELIGIBLE,
                message="No catalogued model satisfies the hard policy constraints.", retryable=False,
            ),
        )

    chain = [decision.chosen, *decision.fallbacks[: request.max_fallbacks]]
    for number, model_id in enumerate(chain, start=1):
        adapter = adapters.get(model_id)
        remaining = deadline - clock()
        if remaining <= 0:
            attempts.append(Attempt(
                number=number, model_id=model_id, outcome="failed", category="dependency_timeout",
                code="DEADLINE_EXCEEDED", latency_ms=0.0, retryable=False,
            ))
            return _failed(attempts, elapsed_ms(), "dependency_timeout", "DEADLINE_EXCEEDED",
                           "The route deadline passed before the next attempt.", False)
        if adapter is None:
            attempts.append(Attempt(
                number=number, model_id=model_id, outcome="failed", category="dependency_unavailable",
                code="ADAPTER_NOT_BUILT", latency_ms=0.0, retryable=True,
            ))
            continue

        call_started = clock()
        try:
            reply = await asyncio.wait_for(
                adapter.complete(request.prompt, request.scenario, number), timeout=remaining
            )
        except (TimeoutError, ProviderError) as exc:
            call_ms = round((clock() - call_started) * 1000, 3)
            is_timeout = isinstance(exc, TimeoutError) or (
                isinstance(exc, ProviderError) and exc.category == "dependency_timeout"
            )
            if is_timeout and not adapter.retry_safe:
                attempts.append(Attempt(
                    number=number, model_id=model_id, outcome="unknown_outcome",
                    category="unknown_remote_outcome", code="REMOTE_OUTCOME_UNKNOWN",
                    latency_ms=call_ms, retryable=False,
                ))
                spec = specs[model_id]
                return Execution(
                    "unknown_outcome", model_id, None, attempts, usage_for(spec, request.prompt, 0),
                    elapsed_ms(),
                    ErrorInfo(
                        category="unknown_remote_outcome", code="REMOTE_OUTCOME_UNKNOWN",
                        message="The call was sent but no confirmed reply arrived. It was not retried.",
                        retryable=False,
                    ),
                )
            if is_timeout:
                category, code, message, retryable = (
                    "dependency_timeout", "PROVIDER_TIMEOUT",
                    "Endpoint did not answer before the deadline", True,
                )
            else:
                category, code, message, retryable = exc.category, exc.code, exc.message, exc.retryable
            attempts.append(Attempt(
                number=number, model_id=model_id, outcome="failed", category=category, code=code,
                latency_ms=call_ms, retryable=retryable,
            ))
            if not retryable:
                return _failed(attempts, elapsed_ms(), category, code, message, False)
            continue

        attempts.append(Attempt(
            number=number, model_id=model_id, outcome="succeeded",
            latency_ms=round((clock() - call_started) * 1000, 3), retryable=False,
        ))
        return Execution(
            "succeeded", model_id, reply.text, attempts,
            usage_for(specs[model_id], request.prompt, reply.output_tokens), elapsed_ms(), None,
        )

    last = attempts[-1] if attempts else None
    return _failed(
        attempts, elapsed_ms(),
        last.category if last and last.category else "dependency_unavailable",
        last.code if last and last.code else "ROUTE_EXHAUSTED",
        "Every candidate in the bounded fallback chain failed.", False,
    )


def _failed(
    attempts: list[Attempt], latency_ms: float, category: str, code: str, message: str, retryable: bool
) -> Execution:
    return Execution(
        "failed", None, None, attempts, None, latency_ms,
        ErrorInfo(category=category, code=code, message=message, retryable=retryable),  # type: ignore[arg-type]
    )
