import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from prometheus_client import Counter, Histogram

tracer = trace.get_tracer("p44-model-router", "1.0.0")
routes = Counter("p44_routes", "Terminal route outcomes", ["strategy", "status"])
attempts = Counter("p44_attempts", "Model attempts by outcome", ["model", "outcome"])
fallback_attempts = Counter("p44_fallback_attempts", "Attempts beyond the first candidate", ["model"])
policy_denials = Counter("p44_policy_denials", "Routes with no eligible model", ["strategy"])
loadtests = Counter("p44_loadtest_runs", "Load-test runs", ["mode"])
route_latency = Histogram(
    "p44_route_duration_seconds",
    "End-to-end route latency including fallback",
    ["strategy"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10),
)


def configure_tracing() -> TracerProvider:
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
    provider = TracerProvider(resource=Resource.create({"service.name": "p44-model-router"}))
    trace.set_tracer_provider(provider)
    if not endpoint:
        return provider
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{endpoint.rstrip('/')}/v1/traces"))
    )
    return provider
