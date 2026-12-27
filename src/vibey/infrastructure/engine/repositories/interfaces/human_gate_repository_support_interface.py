# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HumanGateRepositorySupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.interfaces.gate_answered_draft_builder_interface import (
        GateAnsweredDraftBuilderInterface,
    )


@runtime_checkable
class HumanGateRepositorySupportInterface(Protocol):
    @classmethod
    def gate_answered_drafts(cls) -> GateAnsweredDraftBuilderInterface: ...
