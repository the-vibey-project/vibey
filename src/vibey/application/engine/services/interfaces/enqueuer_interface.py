# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_Enqueuer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord


@runtime_checkable
class EnqueuerInterface(Protocol):
    async def enqueue(
        self,
        job: JobRecord,
        kind: str,
        *,
        revision: int,
        asset_id: str,
        payload: Mapping[str, object] | None = ...,
    ) -> None: ...
