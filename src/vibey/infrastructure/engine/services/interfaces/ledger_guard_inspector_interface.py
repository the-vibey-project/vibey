# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.ledger_guard_status import LedgerGuardStatus

    pass


@runtime_checkable
class LedgerGuardInspectorInterface(Protocol):
    """Reports whether the connecting role can rewrite the ledger."""

    async def inspect(self, conn: Any) -> LedgerGuardStatus:
        """The guard as `conn`'s role sees it: in force, or every reason it is not."""
        ...
