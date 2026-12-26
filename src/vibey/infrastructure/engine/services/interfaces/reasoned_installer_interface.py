# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of an installer that says why it installs what it does (#617, ADR-0016)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.dependency_installer_interface import (
    DependencyInstallerInterface,
)


@runtime_checkable
class ReasonedInstallerInterface(DependencyInstallerInterface, Protocol):
    """A `DependencyInstaller` whose reports begin with the reason for its choice."""
