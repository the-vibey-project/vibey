# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DatabaseRoleReconciler` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.interfaces.app_role_grants_interface import (
        AppRoleGrantsInterface,
    )


@runtime_checkable
class DatabaseRoleReconcilerInterface(Protocol):
    @property
    def grants(self) -> AppRoleGrantsInterface: ...

    async def close_schema(self, owner: Any) -> None:
        """Take CREATE on `public` away from every role but its owner, before any migration runs: a role that can create there can plant an operator or function that an unqualified name in the owner's SQL resolves to (review of #1100)."""
        ...

    async def reconcile(
        self, owner: Any, *, app_role: str, app_password: str | None = ...
    ) -> None: ...
