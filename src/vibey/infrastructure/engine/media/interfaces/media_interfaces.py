# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seams of `infrastructure/media/` (ADR-0016). Interfaces declare; they never consume."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from vibey.domain.engine.ledger import LedgerEvent
from vibey.infrastructure.engine.engines.tailer import LedgerEventDraft


@dataclass(frozen=True, slots=True)
class TransportResponse:
    status: int
    body: bytes


class MediaTransportInterface(Protocol):
    """One HTTP exchange with a media provider: no redirects, a bounded body."""

    async def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str],
        body: bytes | None,
        timeout: float,
        max_bytes: int,
    ) -> TransportResponse: ...


class MediaSpendLedgerInterface(Protocol):
    """The slice of the ledger the spend recorder appends to and reads back."""

    async def append(self, draft: LedgerEventDraft) -> LedgerEvent: ...

    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]: ...
