from ..config import Settings
from ..contracts import ModelSpec
from .azure_openai import AzureOpenAIModelAdapter
from .base import ModelAdapter, Reply
from .fixture import FixtureModelAdapter


def build_adapters(catalog: list[ModelSpec], settings: Settings) -> dict[str, ModelAdapter]:
    """One adapter per routable endpoint. Unconfigured Azure entries get no adapter."""
    adapters: dict[str, ModelAdapter] = {}
    for spec in catalog:
        if spec.provider == "fixture":
            adapters[spec.id] = FixtureModelAdapter(spec, settings.fixture_time_scale)
        elif spec.configured:
            deployment = (
                settings.azure_standard_deployment
                if spec.id == "azure-standard"
                else settings.azure_premium_deployment
            )
            adapters[spec.id] = AzureOpenAIModelAdapter(
                spec, deployment, settings.azure_endpoint, settings.azure_api_version, settings.azure_api_key
            )
    return adapters


__all__ = ["ModelAdapter", "Reply", "FixtureModelAdapter", "AzureOpenAIModelAdapter", "build_adapters"]
