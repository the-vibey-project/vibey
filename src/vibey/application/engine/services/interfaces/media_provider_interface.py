# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.cost_estimate import CostEstimate
    from vibey.domain.engine.models.media_artifact import MediaArtifact
    from vibey.domain.engine.models.media_job import MediaJob
    from vibey.domain.engine.models.media_provider_descriptor import MediaProviderDescriptor
    from vibey.domain.engine.models.moderation_result import ModerationResult


@runtime_checkable
class MediaProviderInterface(Protocol):
    @property
    def descriptor(self) -> MediaProviderDescriptor: ...

    async def is_available(self) -> bool:
        """Capability discovery's liveness half: never raises, never blocks a worker."""
        ...

    async def generate(self, request: Any, *, idempotency_key: str) -> MediaJob:
        """Submit one generation. A repeated submission under the same key returns the
        same operation rather than starting (and billing) a second one."""
        ...

    async def poll_or_resume(self, job: MediaJob) -> MediaJob: ...

    async def download(self, job: MediaJob) -> MediaArtifact: ...

    async def estimate_cost(self, request: Any) -> CostEstimate: ...

    async def moderate(self, artifact: MediaArtifact) -> ModerationResult: ...
