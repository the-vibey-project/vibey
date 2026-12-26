# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production Blob container client factory; the Azure SDK is imported on use."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from vibey.infrastructure.bootstrap.repositories.interfaces.blob_container_client_factory_interface import (
    BlobContainerClientFactoryInterface,
)
from vibey.infrastructure.bootstrap.services.identity import Identity


class BlobContainerClientFactory(BlobContainerClientFactoryInterface):
    def __init__(self, *, credential_builder: Callable[[], Any] | None = None) -> None:
        self._credential_builder = credential_builder or Identity.build_credential

    def create(self, *, container: str, account_url: str | None, conn_str: str | None) -> Any:
        from azure.storage.blob import ContainerClient  # type: ignore[import-not-found]

        if account_url:
            return ContainerClient(
                account_url=account_url,
                container_name=container,
                credential=self._credential_builder(),
            )

        if conn_str:
            return ContainerClient.from_connection_string(
                conn_str=conn_str, container_name=container
            )

        raise ValueError("Either account_url or conn_str must be provided")
