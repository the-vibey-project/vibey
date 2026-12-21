# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.loop import Loop
    from vibey.domain.engine.models.route_candidate import RouteCandidate
    from vibey.domain.engine.models.seat_choice_decision import SeatChoiceDecision
    from vibey.domain.engine.models.seat_cursor import SeatCursor


@runtime_checkable
class SeatChooserInterface(Protocol):
    def choose(
        self,
        *,
        loop_id: Loop,
        candidates: Sequence[RouteCandidate],
        cursors: Sequence[SeatCursor],
        model: str | None,
        pin: str | None,
        default_adapter: str,
    ) -> SeatChoiceDecision:
        """Pick the adapter and seat for one run; never advances a cursor it was told to pin."""
        ...
