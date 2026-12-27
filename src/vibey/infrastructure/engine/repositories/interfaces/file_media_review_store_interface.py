# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FileMediaReviewStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.media_decision_record import MediaDecisionRecord


@runtime_checkable
class FileMediaReviewStoreInterface(Protocol):
    async def load_decision(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int
    ) -> MediaDecisionRecord | None: ...

    async def save_decision(
        self, project_id: UUID, cycle: int, record: MediaDecisionRecord
    ) -> bool: ...

    async def write_preview(self, project_id: UUID, cycle: int, name: str, text: str) -> str: ...

    async def write_review(self, project_id: UUID, cycle: int, text: str) -> str: ...
