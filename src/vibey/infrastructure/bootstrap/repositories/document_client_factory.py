# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production document client factory; `pymongo` is imported on use."""

from __future__ import annotations

from typing import Any

from vibey.infrastructure.bootstrap.repositories.interfaces.document_client_factory_interface import (
    DocumentClientFactoryInterface,
)


class DocumentClientFactory(DocumentClientFactoryInterface):
    def create(self, uri: str, connect_timeout_ms: int) -> Any:
        import pymongo  # type: ignore[import-untyped]

        return pymongo.MongoClient(uri, serverSelectionTimeoutMS=connect_timeout_ms)
