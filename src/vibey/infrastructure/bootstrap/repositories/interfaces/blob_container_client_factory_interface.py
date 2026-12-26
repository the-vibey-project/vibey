# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Builds the Blob container client `BlobHandler` writes to."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class BlobContainerClientFactoryInterface(Protocol):
    def create(self, *, container: str, account_url: str | None, conn_str: str | None) -> Any:
        """A container client with `get_blob_client`. An `ImportError` means the SDK is
        absent; a `ValueError` means neither an account URL nor a connection string."""
        ...
