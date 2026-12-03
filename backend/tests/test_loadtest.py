"""Workload determinism, runner concurrency, percentile report and the report schema."""

import asyncio
import json
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.contracts import LoadTestReport, RouteRequest
from app.loadtest import runner, scenario
from app.loadtest.__main__ import main


def test_workload_is_deterministic_for_a_seed_and_differs_across_seeds():
    first = scenario.build_requests(50, 7, "learning-lab", "local-engineer")
    again = scenario.build_requests(50, 7, "learning-lab", "local-engineer")
    other = scenario.build_requests(50, 8, "learning-lab", "local-engineer")
    assert first == again
    assert first != other


def test_every_generated_payload_is_a_valid_route_request_within_the_declared_mix():
    payloads = scenario.build_requests(300, 3, "learning-lab", "local-engineer")
    for payload in payloads:
        RouteRequest.model_validate(payload)
        assert payload["policy"]["strategy"] in scenario.STRATEGY_MIX
        assert payload["scenario"] in scenario.INJECTION_MIX


async def test_runner_never_exceeds_the_requested_concurrency():
    in_flight = 0
    peak = 0

    async def send(payload):
        nonlocal in_flight, peak
        in_flight += 1
        peak = max(peak, in_flight)
        await asyncio.sleep(0.001)
        in_flight -= 1
        return runner.Sample(latency_ms=1.0, outcome="succeeded", strategy="cost", model="fx-economy-mini")

    samples = await runner.run_samples([{} for _ in range(40)], send, concurrency=4)
    assert len(samples) == 40
    assert peak == 4


def test_report_counts_outcomes_and_computes_percentiles_and_throughput():
    samples = [
        runner.Sample(latency_ms=float(ms), outcome=outcome, strategy="balanced", model="fx-fast-json")
        for ms, outcome in zip(range(1, 101), ["succeeded"] * 90 + ["failed"] * 6 + ["unknown_outcome"] * 4, strict=True)
    ]
    start = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)
    report = runner.build_report(
        samples, concurrency=8, seed=7, mode="in_process", started_at=start,
        finished_at=start, duration_s=2.0,
    )
    assert (report.total, report.succeeded, report.failed, report.unknown_outcome) == (100, 90, 6, 4)
    assert report.error_rate == pytest.approx(0.10)
    assert report.throughput_rps == pytest.approx(50.0)
    assert (report.latency_ms.p50_ms, report.latency_ms.p95_ms, report.latency_ms.p99_ms) == (50.0, 95.0, 99.0)
    assert report.latency_ms.min_ms == 1.0 and report.latency_ms.max_ms == 100.0


def test_report_round_trips_through_its_json_schema_and_rejects_drift():
    samples = [runner.Sample(5.0, "succeeded", "cost", "fx-economy-mini")] * 10
    now = datetime.now(UTC)
    report = runner.build_report(samples, concurrency=2, seed=1, mode="http",
                                 started_at=now, finished_at=now, duration_s=0.5)
    restored = LoadTestReport.model_validate_json(report.model_dump_json())
    assert restored == report
    payload = json.loads(report.model_dump_json())
    payload["extra_field"] = 1
    with pytest.raises(ValidationError):
        LoadTestReport.model_validate(payload)
    payload = json.loads(report.model_dump_json())
    payload["schema_version"] = "p44.loadtest.v0"
    with pytest.raises(ValidationError):
        LoadTestReport.model_validate(payload)


def test_report_refuses_to_invent_latency_for_an_empty_run():
    now = datetime.now(UTC)
    with pytest.raises(ValueError):
        runner.build_report([], concurrency=1, seed=1, mode="http", started_at=now, finished_at=now, duration_s=0)


def test_cli_refuses_to_run_without_the_key_in_the_environment(monkeypatch):
    monkeypatch.delenv("P44_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        main(["--requests", "10", "--concurrency", "1"])


def test_cli_rejects_out_of_range_arguments(monkeypatch):
    monkeypatch.setenv("P44_API_KEY", "irrelevant-for-this-check-0123456789abcdef")
    with pytest.raises(SystemExit):
        main(["--requests", "5"])
