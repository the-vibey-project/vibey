# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seams for adapting a local-service class to the install stack (ADR-0016).

Mirrors `vibey/infrastructure/local_service_installer.py`. The `*Like` Protocols are
structural: `PostgresLocalService` and its status and result types satisfy them without
naming them, so every such class (PostgreSQL today, RabbitMQ next) joins through one adapter.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.interfaces.local_install import DependencyInstaller


@runtime_checkable
class LocalServiceStatusLike(Protocol):
    @property
    def ready(self) -> bool: ...

    @property
    def installed(self) -> bool: ...

    @property
    def detail(self) -> str: ...


@runtime_checkable
class LocalServiceInstallResultLike(Protocol):
    @property
    def ok(self) -> bool: ...

    @property
    def changed(self) -> bool: ...

    @property
    def detail(self) -> str: ...

    @property
    def status(self) -> LocalServiceStatusLike: ...


@runtime_checkable
class LocalServiceLike(Protocol):
    def status(self) -> LocalServiceStatusLike:
        """What is installed and whether it is ready; runs nothing that changes the host."""
        ...

    def install(self) -> LocalServiceInstallResultLike:
        """Install and start the service."""
        ...


@runtime_checkable
class LocalServiceInstallerInterface(DependencyInstaller, Protocol):
    """A `DependencyInstaller` backed by a local-service class."""
