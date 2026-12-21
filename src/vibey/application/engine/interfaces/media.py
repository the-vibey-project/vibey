# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The media-provider port and the seams around it (plan section 14.2).

One vibey-owned protocol, realized by adapters under ``infrastructure/media/``: a
sovereign self-hosted default that is always on, and hosted providers that are
declared-only relays (sub-doctrine 8.b). Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable
from uuid import UUID

from vibey.domain.engine.config import MediaConfig
from vibey.domain.engine.media import (
    CostEstimate,
    MediaArtifact,
    MediaAssetRecord,
    MediaGenerationRequest,
    MediaJob,
    MediaProviderDescriptor,
    ModerationResult,
)
from vibey.domain.engine.visual import MediaModality
from vibey.domain.engine.visual_review import MediaDecisionRecord


class MediaProviderError(RuntimeError):
    """A provider refused or failed a request in a way a retry will not change."""


class MediaProviderUnavailable(MediaProviderError):
    """A provider could not be reached or asked for time; the same request may succeed
    later, so the job waits instead of failing."""


@runtime_checkable
class MediaProvider(Protocol):
    @property
    def descriptor(self) -> MediaProviderDescriptor: ...

    async def is_available(self) -> bool:
        """Capability discovery's liveness half: never raises, never blocks a worker."""
        ...

    async def generate(self, request: MediaGenerationRequest, *, idempotency_key: str) -> MediaJob:
        """Submit one generation. A repeated submission under the same key returns the
        same operation rather than starting (and billing) a second one."""
        ...

    async def poll_or_resume(self, job: MediaJob) -> MediaJob: ...

    async def download(self, job: MediaJob) -> MediaArtifact: ...

    async def estimate_cost(self, request: MediaGenerationRequest) -> CostEstimate: ...

    async def moderate(self, artifact: MediaArtifact) -> ModerationResult: ...


@runtime_checkable
class MediaProviderCatalog(Protocol):
    def providers_for(self, config: MediaConfig) -> tuple[MediaProvider, ...]:
        """Every provider a project may use: the sovereign default, then each one its
        `[media.providers]` declares. Pure construction; nothing is contacted."""
        ...


@runtime_checkable
class MediaAssetStore(Protocol):
    async def load(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int
    ) -> MediaAssetRecord | None: ...

    async def save(self, project_id: UUID, cycle: int, record: MediaAssetRecord) -> None: ...

    async def latest(self, project_id: UUID, cycle: int, asset_id: str) -> MediaAssetRecord | None:
        """The asset's newest revision, or `None` before any exists."""
        ...

    async def write_artifact(
        self, project_id: UUID, cycle: int, revision: int, artifact: MediaArtifact
    ) -> str:
        """Write a revision's file under the visual context and return its path relative
        to the repository. A revision is immutable: the same bytes again are a no-op, and
        different bytes are refused."""
        ...


@runtime_checkable
class MediaCursorStore(Protocol):
    async def load(
        self, project_id: UUID, cycle: int, modality: MediaModality
    ) -> Mapping[str, int]: ...

    async def save(
        self, project_id: UUID, cycle: int, modality: MediaModality, state: Mapping[str, int]
    ) -> None: ...


@runtime_checkable
class MediaSpendRecorder(Protocol):
    async def record(
        self,
        project_id: UUID,
        cycle: int,
        *,
        key: str,
        dollars: float,
        asset_id: str,
        provider_id: str,
    ) -> None:
        """Count a reservation against the cycle's cap, once per `key`."""
        ...


@runtime_checkable
class MediaPromptStore(Protocol):
    async def load(self, project_id: UUID, cycle: int, asset_id: str, revision: int) -> str | None:
        """The prompt a revision was (or will be) generated from, once its prompt job ran."""
        ...

    async def save(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int, prompt: str
    ) -> str:
        """Record a revision's prompt and publish it as `prompts/<asset-id>.md`; returns the
        published path. The same prompt again is a no-op, a different one is refused."""
        ...


@runtime_checkable
class MediaReviewStore(Protocol):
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
