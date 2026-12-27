# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MediaReviewState` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.asset_status_interface import AssetStatusInterface


@runtime_checkable
class MediaReviewStateInterface(Protocol):
    async def newest(
        self, project_id: UUID, cycle: int, asset_ids: tuple[str, ...]
    ) -> tuple[AssetStatusInterface, ...]: ...

    async def pinned(
        self, project_id: UUID, cycle: int, revisions: Mapping[str, int]
    ) -> tuple[AssetStatusInterface, ...]: ...
