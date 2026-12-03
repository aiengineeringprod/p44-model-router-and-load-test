"""The model catalogue. Fixture endpoints are always present and offline.

Azure OpenAI deployments are listed too, but they are routable only when their deployment name and
endpoint are configured. An unconfigured Azure entry stays visible in every decision as
ineligible with reason not_configured. Prices and latencies are illustrative fixture values.
"""

from .config import Settings
from .contracts import ModelSpec


def build_catalog(settings: Settings) -> list[ModelSpec]:
    azure_ready = bool(settings.azure_endpoint)  # key or managed identity, both need the endpoint
    return [
        ModelSpec(
            id="fx-economy-mini", provider="fixture", tier="economy", cost_per_1k_tokens=0.0004,
            p50_latency_ms=220, quality=0.55, capabilities=["chat"], retry_safe=True, configured=True,
            description="Cheapest fixture model. Plain chat only, no structured output.",
        ),
        ModelSpec(
            id="fx-fast-json", provider="fixture", tier="standard", cost_per_1k_tokens=0.0010,
            p50_latency_ms=60, quality=0.70, capabilities=["chat", "json"], retry_safe=True, configured=True,
            description="Fastest fixture model with JSON output.",
        ),
        ModelSpec(
            id="fx-standard-json", provider="fixture", tier="standard", cost_per_1k_tokens=0.0018,
            p50_latency_ms=240, quality=0.82, capabilities=["chat", "json"], retry_safe=True, configured=True,
            description="Balanced fixture model with JSON output.",
        ),
        ModelSpec(
            id="fx-premium-reasoner", provider="fixture", tier="premium", cost_per_1k_tokens=0.0060,
            p50_latency_ms=900, quality=0.96, capabilities=["chat", "json", "reasoning"], retry_safe=False,
            configured=True,
            description="Highest-quality fixture model. Metered and not retry-safe, so a timeout is an unknown outcome.",
        ),
        ModelSpec(
            id="azure-standard", provider="azure_openai", tier="standard", cost_per_1k_tokens=0.0015,
            p50_latency_ms=300, quality=0.82, capabilities=["chat", "json"], retry_safe=False,
            configured=bool(azure_ready and settings.azure_standard_deployment),
            description="Azure OpenAI standard deployment, configured through AZURE_OPENAI_DEPLOYMENT_STANDARD. Live calls not verified.",
        ),
        ModelSpec(
            id="azure-premium", provider="azure_openai", tier="premium", cost_per_1k_tokens=0.0120,
            p50_latency_ms=1200, quality=0.97, capabilities=["chat", "json", "reasoning"], retry_safe=False,
            configured=bool(azure_ready and settings.azure_premium_deployment),
            description="Azure OpenAI premium deployment, configured through AZURE_OPENAI_DEPLOYMENT_PREMIUM. Live calls not verified.",
        ),
    ]
