# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JobPriorityRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.interfaces.priority_event_draft_builder_interface import (
        PriorityEventDraftBuilderInterface,
    )


@runtime_checkable
class JobPriorityRepositoryInterface(Protocol):
    @classmethod
    def priority_event_drafts(cls) -> PriorityEventDraftBuilderInterface: ...
