# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production App Configuration provider factory; the Azure SDK is imported on use."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from vibey.infrastructure.bootstrap.repositories.interfaces.azure_config_provider_factory_interface import (
    AzureConfigProviderFactoryInterface,
)


class AzureConfigProviderFactory(AzureConfigProviderFactoryInterface):
    def __init__(self, load: Callable[..., Any] | None = None) -> None:
        self._load = load

    def create(self, connection_string: str, logger: logging.Logger) -> Any:
        from azure.appconfiguration.provider import load
        from azure.identity import (
            AzureCliCredential,
            ChainedTokenCredential,
            EnvironmentCredential,
            ManagedIdentityCredential,
        )

        # Multi-environment credential chain for Key Vault reference resolution:
        # 1. EnvironmentCredential - Service principal for local dev (AZURE_CLIENT_ID, etc.)
        #    - additionally_allowed_tenants=["*"] allows cross-tenant authentication for Key Vault
        # 2. ManagedIdentityCredential - Azure Functions/App Service with managed identity (production)
        # 3. AzureCliCredential - Fallback for local development with `az login`
        # Order matters: EnvironmentCredential first ensures local dev works immediately
        credential = ChainedTokenCredential(
            EnvironmentCredential(additionally_allowed_tenants=["*"]),
            ManagedIdentityCredential(),
            AzureCliCredential(),
        )

        logger.info(
            "Created ChainedTokenCredential (Environment -> ManagedIdentity -> AzureCli)",
            extra={"operation": "config_init"},
        )

        # Load App Configuration WITH Key Vault credential for resolving Key Vault references
        return (self._load or load)(
            connection_string=connection_string,
            keyvault_credential=credential,
        )
