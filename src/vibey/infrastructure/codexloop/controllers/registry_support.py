# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.codexloop.controllers.interfaces.registry_support_interface import (
    RegistrySupportInterface,
)


class RegistrySupport(RegistrySupportInterface):
    """Registry of generated ``codexloop api`` command paths (drift gate)."""

    REGISTERED_COMMAND_PATHS: set[str] = set()

    @staticmethod
    def register_command_path(path: str) -> None:
        RegistrySupport.REGISTERED_COMMAND_PATHS.add(path)

    @staticmethod
    def clear_registry() -> None:
        RegistrySupport.REGISTERED_COMMAND_PATHS.clear()
