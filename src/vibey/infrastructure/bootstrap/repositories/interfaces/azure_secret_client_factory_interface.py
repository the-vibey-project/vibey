# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Builds the Key Vault client `SecretsRepository` reads and writes."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AzureSecretClientFactoryInterface(Protocol):
    def create(self, vault_url: str) -> Any:
        """A client with `get_secret`, `set_secret`, `begin_delete_secret` and
        `list_properties_of_secrets`. An `ImportError` means the SDK is absent."""
        ...
