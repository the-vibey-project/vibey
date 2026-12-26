# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Builds the streaming ingest client `AdxHandler` ships through."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class KustoIngestClientFactoryInterface(Protocol):
    def create(self, cluster_uri: str, credential: Any) -> Any:
        """A client with `ingest_from_stream`. A `credential` of None means the managed
        identity. An `ImportError` means the SDK is absent."""
        ...
