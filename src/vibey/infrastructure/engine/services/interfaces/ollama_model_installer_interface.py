# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The named contract of the local model's stack installer (#681, ADR-0016)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.dependency_installer_interface import (
    DependencyInstallerInterface,
)


@runtime_checkable
class OllamaModelInstallerInterface(DependencyInstallerInterface, Protocol):
    """A `DependencyInstaller` for one model in Ollama."""
