# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SeedPrompt` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.handoff_brief import HandoffBrief


@runtime_checkable
class SeedPromptInterface(Protocol):
    @staticmethod
    def render_seed_prompt(brief: HandoffBrief) -> str: ...

    @staticmethod
    def closable_ids_in_brief(brief: HandoffBrief) -> frozenset[str]: ...
