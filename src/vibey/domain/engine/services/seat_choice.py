# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The loop's own smooth weighted round robin over the candidates a caller sends
(ADR-0046 sections 1-2, ADR-0005).

Pure: no I/O, no clock. The algorithm is nginx's SWRR, run over the loop's own plain-weight
candidates because capacity and health never cross the wire into a loop. It is deliberately
not `domain/rotation.py::select`, which the outer layer runs over a richer candidate type.

The loop is `vibey.domain.engine.models.loop.Loop`, whose values (`sovereignloop`, `paidloop`) are the
wire spelling ADR-0046 gives.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.domain.engine.models.seat_cursor import SeatCursor
from vibey.domain.engine.services.interfaces.seat_choice_interface import SeatChoiceInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.seat_chooser import SeatChooser


@dataclass(frozen=True, slots=True)
class SeatChoice(SeatChoiceInterface):
    """The chosen adapter and seat, plus every candidate's updated cursor (to persist)."""

    engine_id: str
    seat: str
    cursors: tuple[SeatCursor, ...]

    @classmethod
    @functools.cache
    def seat_chooser(cls) -> SeatChooser:
        from vibey.domain.engine.services.seat_chooser import SeatChooser

        return SeatChooser()

    """The shared instance. Annotated with the interface so `mypy --strict` checks the class
against its seam."""
