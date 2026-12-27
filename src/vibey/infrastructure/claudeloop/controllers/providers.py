# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from anthropic import (
    Anthropic,
    AnthropicAWS,
    AnthropicBedrock,
    AnthropicBedrockMantle,
    AnthropicFoundry,
    AnthropicGoogleCloud,
    AnthropicVertex,
)

from vibey.infrastructure.claudeloop.controllers.interfaces.providers_interface import (
    ProvidersInterface,
)


class Providers(ProvidersInterface):
    """Alternate Anthropic SDK client selection for ``claudeloop api --provider``."""

    ProviderFactory = Callable[..., Any]

    PROVIDER_FACTORIES: dict[str, ProviderFactory] = {
        "first-party": lambda: Anthropic(),
        "aws": lambda: AnthropicAWS(),
        "google-cloud": lambda: AnthropicGoogleCloud(),
        "foundry": lambda: AnthropicFoundry(),
        "bedrock": lambda: AnthropicBedrock(),
        "bedrock-mantle": lambda: AnthropicBedrockMantle(),
        "vertex": lambda: AnthropicVertex(),
    }

    FULL_TREE_PROVIDERS = frozenset({"first-party", "aws", "google-cloud", "foundry"})

    LIMITED_TREE_PROVIDERS = frozenset({"bedrock", "bedrock-mantle", "vertex"})

    @staticmethod
    def build_client(provider: str) -> Any:
        factory = Providers.PROVIDER_FACTORIES.get(provider)
        if factory is None:
            known = ", ".join(sorted(Providers.PROVIDER_FACTORIES))
            msg = f"unknown provider {provider!r}; expected one of: {known}"
            raise ValueError(msg)
        return factory()

    @staticmethod
    def surface_roots_for_provider(provider: str) -> tuple[str, ...]:
        if provider in Providers.FULL_TREE_PROVIDERS:
            return ("messages", "models", "beta")
        if provider in Providers.LIMITED_TREE_PROVIDERS:
            return ("messages", "beta")
        msg = f"unknown provider {provider!r}"
        raise ValueError(msg)
