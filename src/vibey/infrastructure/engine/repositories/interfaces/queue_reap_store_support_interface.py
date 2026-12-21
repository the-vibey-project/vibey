# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `QueueReapStoreSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.interfaces.reap_event_draft_builder_interface import (
        ReapEventDraftBuilderInterface,
    )


@runtime_checkable
class QueueReapStoreSupportInterface(Protocol):
    @classmethod
    def reap_event_drafts(cls) -> ReapEventDraftBuilderInterface: ...
