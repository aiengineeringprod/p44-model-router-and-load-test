"""Deterministic offline endpoint. It waits its declared p50 (scaled) and can inject failures.

Injection applies to the primary attempt only (attempt 1), except all_fail, which fails every
attempt. Injected failures raise the same ProviderError a real adapter would raise, so the
executor cannot tell them apart from genuine provider failures.
"""

import asyncio

from ..contracts import ModelSpec, Scenario
from ..errors import ProviderError
from .base import ModelAdapter, Reply

OUTPUT_TOKENS = 96


def injected_failure(scenario: Scenario, attempt: int) -> ProviderError | None:
    if scenario == "all_fail":
        return ProviderError("dependency_unavailable", "FIXTURE_UNAVAILABLE", "Endpoint returned a server error", True)
    if attempt != 1:
        return None
    if scenario == "primary_error":
        return ProviderError("dependency_unavailable", "FIXTURE_UNAVAILABLE", "Endpoint returned a server error", True)
    if scenario == "primary_rate_limit":
        return ProviderError("rate_limit", "PROVIDER_RATE_LIMITED", "Endpoint shed load", True)
    if scenario == "primary_timeout":
        return ProviderError(
            "dependency_timeout", "PROVIDER_TIMEOUT", "Endpoint did not answer before the deadline", True
        )
    return None


class FixtureModelAdapter(ModelAdapter):
    def __init__(self, spec: ModelSpec, time_scale: float):
        super().__init__(spec)
        self._time_scale = time_scale

    async def complete(self, prompt: str, scenario: Scenario, attempt: int) -> Reply:
        failure = injected_failure(scenario, attempt)
        if failure is not None:
            raise failure
        await asyncio.sleep(self.spec.p50_latency_ms / 1000 * self._time_scale)
        text = (
            f"[{self.spec.id}] fixture reply from the {self.spec.tier} tier "
            f"for a {len(prompt)}-character prompt."
        )
        return Reply(text=text, output_tokens=OUTPUT_TOKENS)
