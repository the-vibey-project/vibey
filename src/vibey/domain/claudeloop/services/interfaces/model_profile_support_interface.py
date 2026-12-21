# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ModelProfileSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.models.model_effort_profile import ModelEffortProfile


@runtime_checkable
class ModelProfileSupportInterface(Protocol):
    @staticmethod
    def parse_effort(value: str) -> Any: ...

    @staticmethod
    def parse_preset(value: str) -> Any: ...

    @staticmethod
    def profile_for_preset(preset: Any, aliases: Any) -> ModelEffortProfile: ...

    @staticmethod
    def resolve_model_ref(model: str | None, aliases: Any) -> str: ...

    @staticmethod
    def resolve_profile(
        *,
        preset: str | None = ...,
        model: str | None = ...,
        effort: str | None = ...,
        aliases: Any = ...,
    ) -> ModelEffortProfile:
        """Resolve CLI/config inputs to a concrete profile."""
        ...

    @staticmethod
    def escalate_profile(current: ModelEffortProfile, aliases: Any) -> ModelEffortProfile:
        """Move one step up: low→medium→high preset, then effort toward max."""
        ...

    @staticmethod
    def downgrade_profile(current: ModelEffortProfile, aliases: Any) -> ModelEffortProfile:
        """Move one step down: high→medium→low preset; at low, effort floor is medium."""
        ...
