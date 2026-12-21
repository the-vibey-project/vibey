# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HttpMediaProvider` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.cost_estimate import CostEstimate
    from vibey.domain.engine.models.media_artifact import MediaArtifact
    from vibey.domain.engine.models.media_job import MediaJob
    from vibey.domain.engine.models.moderation_result import ModerationResult
    from vibey.domain.engine.services.interfaces.media_generation_request_interface import (
        MediaGenerationRequestInterface,
    )


@runtime_checkable
class HttpMediaProviderInterface(Protocol):
    async def is_available(self) -> bool: ...

    async def estimate_cost(self, request: MediaGenerationRequestInterface) -> CostEstimate:
        """The declared figure, one asset being one unit: the human's declaration is what the spend gate bounds, so a server's own number cannot raise it."""
        ...

    async def generate(
        self, request: MediaGenerationRequestInterface, *, idempotency_key: str
    ) -> MediaJob: ...

    async def poll_or_resume(self, job: MediaJob) -> MediaJob: ...

    async def download(self, job: MediaJob) -> MediaArtifact: ...

    async def moderate(self, artifact: MediaArtifact) -> ModerationResult: ...
