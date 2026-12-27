# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ProjectAbandonmentStoreSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.interfaces.gate_withdrawn_draft_builder_interface import (
        GateWithdrawnDraftBuilderInterface,
    )


@runtime_checkable
class ProjectAbandonmentStoreSupportInterface(Protocol):
    @classmethod
    def gate_withdrawn_drafts(cls) -> GateWithdrawnDraftBuilderInterface: ...
