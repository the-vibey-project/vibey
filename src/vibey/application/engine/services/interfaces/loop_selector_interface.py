# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping

    from vibey.application.engine.contracts.loop_decision import LoopDecision
    from vibey.application.engine.contracts.weighted_candidates import WeightedCandidates
    from vibey.domain.engine.models.adapter_exclusion import AdapterExclusion
    from vibey.domain.engine.models.loop import Loop


@runtime_checkable
class LoopSelectorInterface(Protocol):
    """The contract of `application/engine/services/loop_selector.py::LoopSelector`."""

    def choose(
        self, weighted: WeightedCandidates, *, excluded: Mapping[Loop, str] | None = ...
    ) -> LoopDecision | None:
        """The first preferred loop, not a key of `excluded`, that holds a candidate of
        positive weight; None when no loop does. `excluded` maps a loop that answered
        unroutable for this selection to the reason it gave."""
        ...

    def sovereign_exclusions(
        self, weighted: WeightedCandidates, *, excluded: Mapping[Loop, str] | None = ...
    ) -> tuple[AdapterExclusion, ...]:
        """Why each sovereign adapter of the pool could not take the job."""
        ...
