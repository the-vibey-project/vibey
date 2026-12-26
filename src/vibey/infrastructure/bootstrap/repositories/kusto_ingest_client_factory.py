# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production Kusto ingest client factory; the Azure SDK is imported on use."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from vibey.infrastructure.bootstrap.repositories.interfaces.kusto_ingest_client_factory_interface import (
    KustoIngestClientFactoryInterface,
)
from vibey.infrastructure.bootstrap.services.identity import Identity


class KustoIngestClientFactory(KustoIngestClientFactoryInterface):
    def __init__(self, *, credential_builder: Callable[[], Any] | None = None) -> None:
        self._credential_builder = credential_builder or Identity.build_credential

    def create(self, cluster_uri: str, credential: Any) -> Any:
        from azure.kusto.data import KustoConnectionStringBuilder
        from azure.kusto.ingest import KustoStreamingIngestClient

        kcsb = KustoConnectionStringBuilder.with_azure_token_credential(
            cluster_uri, credential if credential is not None else self._credential_builder()
        )
        return KustoStreamingIngestClient(kcsb)
