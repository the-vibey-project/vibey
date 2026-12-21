# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.claudeloop.controllers.interfaces.registry_interface import (
    RegistryInterface,
)


class Registry(RegistryInterface):
    """Registry of generated ``claudeloop api`` command paths (drift gate)."""

    REGISTERED_COMMAND_PATHS: set[str] = set()

    @staticmethod
    def register_command_path(path: str) -> None:
        Registry.REGISTERED_COMMAND_PATHS.add(path)

    @staticmethod
    def clear_registry() -> None:
        Registry.REGISTERED_COMMAND_PATHS.clear()
