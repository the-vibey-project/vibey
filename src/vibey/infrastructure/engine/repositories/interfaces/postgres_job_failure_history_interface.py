# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresJobFailureHistory` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.domain.engine.services.interfaces.failure_signature_interface import (
        FailureSignatureInterface,
    )


@runtime_checkable
class PostgresJobFailureHistoryInterface(Protocol):
    async def record(
        self, job: JobRecord, signature: FailureSignatureInterface, *, detail: str
    ) -> None: ...

    async def recent(
        self, job: JobRecord, *, limit: int
    ) -> tuple[FailureSignatureInterface, ...]: ...
