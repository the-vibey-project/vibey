# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ArtifactInspector` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.media_artifact import MediaArtifact
    from vibey.domain.engine.models.moderation_result import ModerationResult


@runtime_checkable
class ArtifactInspectorInterface(Protocol):
    def inspect(self, artifact: MediaArtifact) -> ModerationResult: ...
