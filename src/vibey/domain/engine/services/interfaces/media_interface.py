# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Media` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.media_candidate import MediaCandidate
    from vibey.domain.engine.models.media_provider_runtime import MediaProviderRuntime
    from vibey.domain.engine.models.media_requirement import MediaRequirement
    from vibey.domain.engine.models.media_selection import MediaSelection


@runtime_checkable
class MediaInterface(Protocol):
    @staticmethod
    def eligible(
        runtimes: Sequence[MediaProviderRuntime], *, requirement: MediaRequirement
    ) -> tuple[MediaProviderRuntime, ...]: ...

    @staticmethod
    def select(candidates: Sequence[MediaCandidate]) -> MediaSelection:
        """Smooth Weighted Round Robin over eligible providers for one modality."""
        ...

    @staticmethod
    def media_job_subject(
        *, visual_revision: int, asset_id: str, provider_id: str, prompt_digest: str
    ) -> str:
        """The idempotency identity of one generation: plan section 14.3's ``(project, cycle, visual_revision, asset_id, provider, prompt_digest)`` with the project and cycle supplied by ``idempotency_key`` around it."""
        ...

    @staticmethod
    def media_asset_id(screen_id: str, asset_key: str) -> str:
        """One asset's id across the whole inventory: the manifest key is only unique within its screen, so the id carries both, restricted to what is safe in a file name."""
        ...
