# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerGuard` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.interfaces.app_role_grants_interface import (
        AppRoleGrantsInterface,
    )


@runtime_checkable
class LedgerGuardInterface(Protocol):
    @classmethod
    def app_role_grants(cls) -> AppRoleGrantsInterface: ...
