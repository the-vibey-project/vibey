# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production email client factory; the Azure SDK is imported on use."""

from __future__ import annotations

from typing import Any

from vibey.infrastructure.bootstrap.repositories.interfaces.email_client_factory_interface import (
    EmailClientFactoryInterface,
)


class EmailClientFactory(EmailClientFactoryInterface):
    def create(self, connection_string: str) -> Any:
        from azure.communication.email import EmailClient  # type: ignore[import-untyped]

        return EmailClient.from_connection_string(connection_string)
