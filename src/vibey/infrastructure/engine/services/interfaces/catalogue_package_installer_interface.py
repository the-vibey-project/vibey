# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The named contract for the generic catalogue installer (#678, ADR-0016)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.dependency_installer_interface import (
    DependencyInstallerInterface,
)


@runtime_checkable
class CataloguePackageInstallerInterface(DependencyInstallerInterface, Protocol):
    """A `DependencyInstaller` served by one catalogue entry's declared recipe."""
