# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BlobHandler` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import logging
from typing import Protocol, runtime_checkable

from vibey.infrastructure.bootstrap.repositories.interfaces.blob_container_client_factory_interface import (
    BlobContainerClientFactoryInterface,
)


@runtime_checkable
class BlobHandlerInterface(Protocol):
    @staticmethod
    def make_blob_handler(
        client_factory: BlobContainerClientFactoryInterface | None = None,
    ) -> logging.Handler | None: ...
