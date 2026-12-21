# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LocalAuthProbe` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.local_auth_finding import LocalAuthFinding
    from vibey.infrastructure.engine.repositories.interfaces.migrator_interface import (
        MigratorInterface,
    )


@runtime_checkable
class LocalAuthProbeInterface(Protocol):
    def endpoints(self, app_url: str) -> tuple[tuple[str, int], ...]:
        """Where to knock: the DSN's own host, plus the local sockets when it is local."""
        ...

    async def probe(self, app: MigratorInterface, app_url: str) -> LocalAuthFinding: ...
