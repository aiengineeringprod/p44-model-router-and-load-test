import json
import os
from dataclasses import dataclass, field

from .contracts import Principal


@dataclass(frozen=True)
class Settings:
    """Runtime configuration. Secrets come from the environment, never from source.

    fixture_time_scale multiplies the declared p50 latency of fixture endpoints. 1.0 means a
    fixture model really waits its declared p50. Tests set 0.0 to stay fast and deterministic.
    """

    database_url: str
    auth_keys: dict[str, Principal] = field(default_factory=dict)
    fixture_time_scale: float = 1.0
    azure_endpoint: str = ""
    azure_api_version: str = "2024-10-21"
    azure_api_key: str = ""
    azure_standard_deployment: str = ""
    azure_premium_deployment: str = ""
    stale_after_seconds: float = 150.0
    hardware_label: str = ""

    @classmethod
    def from_env(cls) -> "Settings":
        keys = json.loads(os.environ["AUTH_KEYS"])
        if not isinstance(keys, dict) or not keys:
            raise ValueError("AUTH_KEYS must be a non-empty object")
        if any(len(key) < 32 or key.startswith("replace-") for key in keys):
            raise ValueError("Every API key must be random and at least 32 characters")
        return cls(
            database_url=os.environ["DATABASE_URL"],
            auth_keys={key: Principal.model_validate(value) for key, value in keys.items()},
            fixture_time_scale=float(os.getenv("FIXTURE_TIME_SCALE", "1.0")),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT", ""),
            azure_api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
            azure_api_key=os.getenv("AZURE_OPENAI_API_KEY", ""),
            azure_standard_deployment=os.getenv("AZURE_OPENAI_DEPLOYMENT_STANDARD", ""),
            azure_premium_deployment=os.getenv("AZURE_OPENAI_DEPLOYMENT_PREMIUM", ""),
            hardware_label=os.getenv("P44_HARDWARE_LABEL", ""),
        )
