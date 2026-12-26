# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Loads the App Configuration provider `EnhancedConfigRepository` reads."""

from __future__ import annotations

import logging
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AzureConfigProviderFactoryInterface(Protocol):
    def create(self, connection_string: str, logger: logging.Logger) -> Any:
        """A mapping-like provider (`get`, iteration, `refresh`), with Key Vault references
        resolved. An `ImportError` means the SDK is absent."""
        ...
