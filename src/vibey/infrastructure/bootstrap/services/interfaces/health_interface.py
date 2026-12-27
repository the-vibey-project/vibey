# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Health` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from vibey.infrastructure.bootstrap.repositories.interfaces.app_configuration_client_factory_interface import (
    AppConfigurationClientFactoryInterface,
)


@runtime_checkable
class HealthInterface(Protocol):
    @staticmethod
    def check_app_config_health(
        client_factory: AppConfigurationClientFactoryInterface | None = None,
    ) -> dict[str, Any]:
        """Verify Azure App Configuration is reachable and credentials are valid."""
        ...

    @staticmethod
    def check_app_insights_health() -> dict[str, Any]:
        """Verify ``APPLICATIONINSIGHTS_CONNECTION_STRING`` is set."""
        ...

    @staticmethod
    def check_app_insights_logging() -> dict[str, Any]:
        """Verify an Azure Monitor logging handler was attached by bootstrap."""
        ...
