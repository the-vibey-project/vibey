# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production App Configuration client factory; the Azure SDK is imported on use."""

from __future__ import annotations

from typing import Any

from vibey.infrastructure.bootstrap.repositories.interfaces.app_configuration_client_factory_interface import (
    AppConfigurationClientFactoryInterface,
)


class AppConfigurationClientFactory(AppConfigurationClientFactoryInterface):
    def create(self, *, connection_string: str, endpoint: str) -> Any:
        from azure.appconfiguration import (
            AzureAppConfigurationClient,  # type: ignore[import-not-found]
        )
        from azure.identity import DefaultAzureCredential  # type: ignore[import-not-found]

        if connection_string:
            return AzureAppConfigurationClient.from_connection_string(connection_string)
        return AzureAppConfigurationClient(endpoint, DefaultAzureCredential())
