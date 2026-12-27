# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AcpPostgresInstaller` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.postgres_install_outcome import PostgresInstallOutcome
    from vibey.application.engine.contracts.postgres_readiness import PostgresReadiness


@runtime_checkable
class AcpPostgresInstallerInterface(Protocol):
    def status(self) -> PostgresReadiness: ...

    def install(self) -> PostgresInstallOutcome: ...
