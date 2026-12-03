"""HTTP load-test command: python -m app.loadtest --url http://127.0.0.1:8244 --out report.json

It drives POST /api/v1/routes over real HTTP with the same routing-mix-v1 workload and the same
asyncio runner as the in-process endpoint. The API key is read from the P44_API_KEY environment
variable, never from argv, so it cannot leak into shell history or process listings.
"""

import argparse
import asyncio
import os
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx

from ..contracts import LoadTestReport
from . import runner, scenario


def _sample_from(status_code: int, body: dict, latency_ms: float, strategy: str) -> runner.Sample:
    if status_code == 200 and isinstance(body, dict) and body.get("status") in {"succeeded", "failed", "unknown_outcome"}:
        return runner.Sample(latency_ms, body["status"], strategy, body.get("chosen_model"))
    return runner.Sample(latency_ms, "failed", strategy, None)


async def run(args: argparse.Namespace) -> LoadTestReport:
    api_key = os.environ.get("P44_API_KEY", "")
    if not api_key:
        raise SystemExit("Set P44_API_KEY in the environment (never pass it as an argument).")
    payloads = scenario.build_requests(args.requests, args.seed, args.tenant, args.caller)
    headers = {"X-API-Key": api_key}

    async with httpx.AsyncClient(base_url=args.url, headers=headers, timeout=30.0) as client:

        async def send(payload: dict) -> runner.Sample:
            started = time.perf_counter()
            try:
                response = await client.post(
                    "/api/v1/routes", json=payload, headers={"Idempotency-Key": f"lt-{uuid.uuid4().hex}"}
                )
                body = response.json()
                status_code = response.status_code
            except (httpx.HTTPError, ValueError):
                status_code, body = 0, {}
            latency_ms = (time.perf_counter() - started) * 1000
            return _sample_from(status_code, body, latency_ms, payload["policy"]["strategy"])

        return await runner.run_load_test(
            payloads, send, concurrency=args.concurrency, seed=args.seed, mode="http"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the P44 routing-mix-v1 load test over HTTP.")
    parser.add_argument("--url", default="http://127.0.0.1:8244")
    parser.add_argument("--tenant", default="learning-lab")
    parser.add_argument("--caller", default="local-engineer")
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--out", type=Path, default=None, help="Write the validated JSON report here.")
    args = parser.parse_args(argv)
    if not 10 <= args.requests <= 5000 or not 1 <= args.concurrency <= 64:
        parser.error("requests must be 10-5000 and concurrency 1-64")
    started = datetime.now(UTC)
    report = asyncio.run(run(args))
    print(report.model_dump_json(indent=2))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
        print(f"wrote {args.out} ({(datetime.now(UTC) - started).total_seconds():.1f}s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
