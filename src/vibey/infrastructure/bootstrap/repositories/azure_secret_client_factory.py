# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production Key Vault client factory; the Azure SDK is imported on use."""

from __future__ import annotations

from typing import Any

from vibey.infrastructure.bootstrap.repositories.interfaces.azure_secret_client_factory_interface import (
    AzureSecretClientFactoryInterface,
)


class AzureSecretClientFactory(AzureSecretClientFactoryInterface):
    def create(self, vault_url: str) -> Any:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient

        return SecretClient(vault_url=vault_url, credential=DefaultAzureCredential())
