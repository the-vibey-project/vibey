# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class DatabaseRoleReconcilerInterface(Protocol):
    """Makes the application role's privileges exactly the declared ones."""

    @property
    def grants(self) -> Any: ...

    async def close_schema(self, owner: Any) -> None:
        """Take CREATE on `public` from every role but its owner, before migrating."""
        ...

    async def reconcile(self, owner: Any, *, app_role: str, app_password: str | None = ...) -> None:
        """On the owner's connection: create `app_role` if it is missing and a password
        is given, refuse one that is a superuser or the owner, then revoke everything
        and grant exactly the declared privileges."""
        ...
