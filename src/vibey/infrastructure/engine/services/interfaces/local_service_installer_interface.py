# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.dependency_installer_interface import (
    DependencyInstallerInterface,
)


@runtime_checkable
class LocalServiceInstallerInterface(DependencyInstallerInterface, Protocol):
    """A `DependencyInstaller` backed by a local-service class."""
