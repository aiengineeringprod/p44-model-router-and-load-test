"""Azure OpenAI deployment adapter built on LangChain AzureChatOpenAI.

Built only for catalogue entries whose deployment is configured. Credentials: an API key if
AZURE_OPENAI_API_KEY is set, otherwise Entra ID through DefaultAzureCredential (managed identity
in Azure). SDK retries are disabled because the router is the only retry authority.
Fault injection does not apply to Azure endpoints. Live calls were NOT verified in this project.
"""

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import AzureChatOpenAI
from openai import APIStatusError, APITimeoutError, RateLimitError
from pydantic import SecretStr

from ..contracts import ModelSpec, Scenario
from ..errors import ProviderError
from .base import ModelAdapter, Reply


class AzureOpenAIModelAdapter(ModelAdapter):
    def __init__(self, spec: ModelSpec, deployment: str, endpoint: str, api_version: str, api_key: str):
        super().__init__(spec)
        kwargs: dict = {
            "azure_endpoint": endpoint,
            "azure_deployment": deployment,
            "api_version": api_version,
            "temperature": 0,
            "max_retries": 0,
        }
        if api_key:
            kwargs["api_key"] = SecretStr(api_key)
        else:
            from azure.identity import DefaultAzureCredential, get_bearer_token_provider

            kwargs["azure_ad_token_provider"] = get_bearer_token_provider(
                DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"
            )
        self._chat = AzureChatOpenAI(**kwargs)

    async def complete(self, prompt: str, scenario: Scenario, attempt: int) -> Reply:
        try:
            message = await self._chat.ainvoke(
                [SystemMessage(content="You are a concise assistant."), HumanMessage(content=prompt)]
            )
        except RateLimitError as exc:
            raise ProviderError("rate_limit", "PROVIDER_RATE_LIMITED", "Provider rate limit reached", True) from exc
        except APITimeoutError as exc:
            raise ProviderError("dependency_timeout", "PROVIDER_TIMEOUT", "Provider timed out", True) from exc
        except APIStatusError as exc:
            raise ProviderError(
                "dependency_unavailable", "PROVIDER_ERROR", "Provider returned an error", True
            ) from exc
        except Exception as exc:  # noqa: BLE001 - normalised so provider text never leaks
            raise ProviderError(
                "dependency_unavailable", "PROVIDER_ERROR", "Provider call failed", False
            ) from exc
        usage = message.usage_metadata or {}
        output_tokens = int(usage.get("output_tokens") or max(1, len(str(message.content)) // 4))
        return Reply(text=str(message.content), output_tokens=output_tokens)
