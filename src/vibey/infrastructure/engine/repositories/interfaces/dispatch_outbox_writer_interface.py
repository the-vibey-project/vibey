# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DispatchOutboxWriter` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncConnection

    from vibey.domain.engine.services.job_dispatch import JobDispatch


@runtime_checkable
class DispatchOutboxWriterInterface(Protocol):
    async def write(
        self, conn: AsyncConnection, dispatch: JobDispatch, *, key_suffix: str = ""
    ) -> bool: ...
