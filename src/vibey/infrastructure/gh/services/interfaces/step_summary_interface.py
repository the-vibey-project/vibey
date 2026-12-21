# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `StepSummary` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.turn_outcome_interface import (
        TurnOutcomeInterface,
    )


@runtime_checkable
class StepSummaryInterface(Protocol):
    @staticmethod
    def percentile(values: Sequence[float], share: float) -> float | None: ...

    @staticmethod
    def error_kind(status: int) -> str:
        """A failed turn, named by what the runner did: refused it, never answered, or other."""
        ...

    @classmethod
    def build(
        cls,
        parallel: int,
        num_ctx: int,
        outcomes: Sequence[TurnOutcomeInterface],
        memory: Mapping[str, Any],
        facts_before: Mapping[str, Any],
        facts_after: Mapping[str, Any],
        settings: Mapping[str, str],
    ) -> dict[str, Any]: ...

    @staticmethod
    def agreement(step: Mapping[str, Any], baseline: Mapping[str, Any]) -> dict[str, Any]:
        """How often this step's answers match the baseline's, turn by turn."""
        ...
