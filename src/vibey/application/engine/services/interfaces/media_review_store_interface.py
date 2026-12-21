# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.media_decision_record import MediaDecisionRecord


@runtime_checkable
class MediaReviewStoreInterface(Protocol):
    async def load_decision(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int
    ) -> MediaDecisionRecord | None: ...

    async def save_decision(
        self, project_id: UUID, cycle: int, record: MediaDecisionRecord
    ) -> bool:
        """A decision is immutable: the same one again is a no-op (`False`), a different one
        for the same revision is refused (`ValueError`); `True` when it was written."""
        ...

    async def write_preview(self, project_id: UUID, cycle: int, name: str, text: str) -> str:
        """Write `previews/<name>.md` under the visual context; returns its path."""
        ...

    async def write_review(self, project_id: UUID, cycle: int, text: str) -> str:
        """Write `visual-review.md` under the visual context; returns its path."""
        ...
