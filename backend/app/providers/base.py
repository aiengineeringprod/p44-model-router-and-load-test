"""The one interface every model adapter implements.

An adapter turns one prompt into one endpoint call and either returns a Reply or raises a
ProviderError. Routing, fallback, deadlines and persistence live outside adapters, so they behave
the same for every endpoint.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from ..contracts import ModelSpec, Scenario


@dataclass(frozen=True)
class Reply:
    text: str
    output_tokens: int


class ModelAdapter(ABC):
    def __init__(self, spec: ModelSpec):
        self.spec = spec

    @property
    def model_id(self) -> str:
        return self.spec.id

    @property
    def retry_safe(self) -> bool:
        """True only if repeating a timed-out call cannot duplicate metered work."""
        return self.spec.retry_safe

    @abstractmethod
    async def complete(self, prompt: str, scenario: Scenario, attempt: int) -> Reply: ...
