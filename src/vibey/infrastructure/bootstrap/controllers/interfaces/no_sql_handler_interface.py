# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `NoSqlHandler` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import logging
from typing import Protocol, runtime_checkable

from vibey.infrastructure.bootstrap.repositories.interfaces.document_client_factory_interface import (
    DocumentClientFactoryInterface,
)


@runtime_checkable
class NoSqlHandlerInterface(Protocol):
    def emit(self, record: logging.LogRecord) -> None: ...

    @staticmethod
    def make_nosql_handler(
        client_factory: DocumentClientFactoryInterface | None = None,
    ) -> logging.Handler | None: ...
