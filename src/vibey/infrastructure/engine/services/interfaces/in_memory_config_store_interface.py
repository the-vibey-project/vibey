# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The in-memory config-store seam.

Mirrors `vibey/infrastructure/config_store/in_memory.py` (ADR-0016). Interfaces
declare; they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.config_store_port_interface import (
    ConfigStorePortInterface,
)


@runtime_checkable
class InMemoryConfigStoreInterface(ConfigStorePortInterface, Protocol):
    """The in-memory implementation of the ConfigStore port."""
