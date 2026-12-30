# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from uuid import UUID


@runtime_checkable
class LoginRefresherInterface(Protocol):
    """The contract of `application/engine/services/login_refresher.py`."""

    async def refresh(self, project_id: UUID) -> None:
        """Recheck, and record, every ageing paid login of this worker's pool."""
        ...

    def forget(self, project_id: UUID) -> None: ...
