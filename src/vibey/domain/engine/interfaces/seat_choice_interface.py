# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contracts for the loop's seat chooser (ADR-0046 sections 1-2, ADR-0016).

Mirrors `vibey/domain/seat_choice.py`. Interfaces declare; they never consume. The domain
types are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.engine import Loop
    from vibey.domain.engine.run_protocol import RouteCandidate
    from vibey.domain.engine.seat_choice import SeatChoice, SeatCursor


@runtime_checkable
class SeatCursorInterface(Protocol):
    @property
    def engine_id(self) -> str: ...

    @property
    def current(self) -> int: ...

    @property
    def order(self) -> int: ...


@runtime_checkable
class SeatChoiceInterface(Protocol):
    @property
    def engine_id(self) -> str: ...

    @property
    def seat(self) -> str: ...

    @property
    def cursors(self) -> tuple[SeatCursor, ...]: ...


@runtime_checkable
class SeatChoiceDecisionInterface(Protocol):
    @property
    def choice(self) -> SeatChoice | None: ...

    @property
    def reason(self) -> str: ...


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
    ) -> SeatChoiceDecisionInterface:
        """Pick the adapter and seat for one run; never advances a cursor it was told to pin."""
        ...
