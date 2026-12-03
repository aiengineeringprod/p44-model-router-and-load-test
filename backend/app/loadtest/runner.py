"""Asyncio load generator and report builder.

The generator runs a fixed number of workers. Each worker pulls the next payload from a shared
queue and awaits a send() callable. Latency is measured with perf_counter around that call. The same
engine serves the in-process API endpoint and the HTTP command-line tool, so the report schema is
identical in both modes.
"""

import asyncio
import os
import platform
import sys
import time
import uuid
from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from ..contracts import (
    LatencyStats,
    LoadTestEnvironment,
    LoadTestReport,
    LoadTestScenario,
    nearest_rank,
)
from . import scenario as workload


@dataclass(frozen=True)
class Sample:
    latency_ms: float
    outcome: str  # succeeded | failed | unknown_outcome
    strategy: str
    model: str | None


SendFn = Callable[[dict[str, Any]], Awaitable[Sample]]


async def run_samples(payloads: list[dict[str, Any]], send: SendFn, concurrency: int) -> list[Sample]:
    queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    for payload in payloads:
        queue.put_nowait(payload)
    results: list[Sample] = []

    async def worker() -> None:
        while True:
            try:
                payload = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            results.append(await send(payload))

    await asyncio.gather(*(worker() for _ in range(concurrency)))
    return results


def latency_stats(latencies_ms: list[float]) -> LatencyStats:
    ordered = sorted(latencies_ms)
    return LatencyStats(
        p50_ms=round(nearest_rank(ordered, 50), 3),
        p95_ms=round(nearest_rank(ordered, 95), 3),
        p99_ms=round(nearest_rank(ordered, 99), 3),
        mean_ms=round(sum(ordered) / len(ordered), 3),
        min_ms=round(ordered[0], 3),
        max_ms=round(ordered[-1], 3),
    )


def describe_environment() -> LoadTestEnvironment:
    label = os.getenv("P44_HARDWARE_LABEL") or ""
    hardware = ", ".join(part for part in [label, platform.machine(), f"{os.cpu_count()} logical CPUs"] if part)
    return LoadTestEnvironment(
        hardware=hardware, python=sys.version.split()[0], platform=platform.platform(terse=True)
    )


def build_report(
    samples: list[Sample],
    *,
    concurrency: int,
    seed: int,
    mode: str,
    started_at: datetime,
    finished_at: datetime,
    duration_s: float,
) -> LoadTestReport:
    if not samples:
        raise ValueError("a load-test report needs at least one sample")
    outcomes = Counter(sample.outcome for sample in samples)
    succeeded = outcomes.get("succeeded", 0)
    failed = outcomes.get("failed", 0)
    unknown = outcomes.get("unknown_outcome", 0)
    total = len(samples)
    return LoadTestReport(
        id=str(uuid.uuid4()),
        scenario=LoadTestScenario(
            name=workload.SCENARIO_NAME,
            description=workload.DESCRIPTION,
            concurrency=concurrency,
            requests=total,
            seed=seed,
            strategy_mix=workload.STRATEGY_MIX,
            injection_mix=workload.INJECTION_MIX,
            mode="in_process" if mode == "in_process" else "http",
        ),
        environment=describe_environment(),
        started_at=started_at,
        finished_at=finished_at,
        duration_s=round(duration_s, 3),
        total=total,
        succeeded=succeeded,
        failed=failed,
        unknown_outcome=unknown,
        error_rate=round((failed + unknown) / total, 4),
        throughput_rps=round(total / duration_s, 3) if duration_s > 0 else 0.0,
        latency_ms=latency_stats([sample.latency_ms for sample in samples]),
        by_strategy=dict(Counter(sample.strategy for sample in samples)),
        by_model=dict(Counter(sample.model or "none" for sample in samples)),
    )


async def run_load_test(
    payloads: list[dict[str, Any]], send: SendFn, *, concurrency: int, seed: int, mode: str
) -> LoadTestReport:
    started_at = datetime.now(UTC)
    started = time.perf_counter()
    samples = await run_samples(payloads, send, concurrency)
    duration = time.perf_counter() - started
    return build_report(
        samples, concurrency=concurrency, seed=seed, mode=mode,
        started_at=started_at, finished_at=datetime.now(UTC), duration_s=duration,
    )
