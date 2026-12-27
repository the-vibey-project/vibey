# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.cluster_check import ClusterCheck


@runtime_checkable
class DatabaseSecurityChecksInterface(Protocol):
    """ADR-0055's checks: the ledger guard, and password-less access to the roles it
    cannot guard against."""

    async def run(self, conn: Any, dsn: str) -> tuple[ClusterCheck, ...]:
        """``ledger-guard`` and ``local-auth``, as the role ``conn`` is connected as."""
        ...
