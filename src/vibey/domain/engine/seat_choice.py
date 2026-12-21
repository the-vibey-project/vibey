# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The loop's own smooth weighted round robin over the candidates a caller sends
(ADR-0046 sections 1-2, ADR-0005).

Pure: no I/O, no clock. The algorithm is nginx's SWRR, run over the loop's own plain-weight
candidates because capacity and health never cross the wire into a loop. It is deliberately
not `domain/rotation.py::select`, which the outer layer runs over a richer candidate type.

The loop is `vibey.domain.engine.engine.Loop`, whose values (`sovereignloop`, `paidloop`) are the
wire spelling ADR-0046 gives.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from vibey.domain.engine.engine import Loop
from vibey.domain.engine.interfaces.seat_choice_interface import SeatChooserInterface
from vibey.domain.engine.residency import SeatSlug
from vibey.domain.engine.run_protocol import RouteCandidate


@dataclass(frozen=True, slots=True)
class SeatCursor:
    """One adapter's SWRR state inside one loop, for one project (or the pinned/project-less
    bucket, keyed None by the caller). `order` is fixed the first time an adapter is seen for
    a project, so ties break by first-seen order, matching `default_adapter`'s claim to
    order 0 when it is the first candidate offered."""

    engine_id: str
    current: int
    order: int


@dataclass(frozen=True, slots=True)
class SeatChoice:
    """The chosen adapter and seat, plus every candidate's updated cursor (to persist)."""

    engine_id: str
    seat: str
    cursors: tuple[SeatCursor, ...]


@dataclass(frozen=True, slots=True)
class SeatChoiceDecision:
    """`choice` is None exactly when nothing could be chosen; `reason` is always set, and is
    the text a router turns into `RunRouted.reason` on an unroutable result."""

    choice: SeatChoice | None
    reason: str


class SeatChooser:
    """The loop's own smooth weighted round robin (ADR-0005) over the plain-weight
    candidates a caller sends, tie-broken by `default_adapter` and overridable by `pin`.
    """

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
        offered = {c.engine_id: c.weight for c in candidates}
        if pin is not None:
            if pin not in offered:
                return SeatChoiceDecision(
                    None, f"pinned engine {pin} is not offered as a candidate"
                )
            return SeatChoiceDecision(self._pinned(pin, model=model, cursors=cursors), reason="")
        if not any(weight > 0 for weight in offered.values()):
            return SeatChoiceDecision(None, f"no adapter of {loop_id.value} has positive weight")
        by_id, order = self._seed(cursors, candidates, default_adapter)
        winner = self._advance(by_id, offered)
        updated = tuple(
            SeatCursor(engine_id=eid, current=state.current, order=order[eid])
            for eid, state in sorted(by_id.items(), key=lambda item: order[item[0]])
        )
        return SeatChoiceDecision(
            SeatChoice(engine_id=winner, seat=self._seat(winner, model), cursors=updated),
            reason="",
        )

    def _pinned(
        self, engine_id: str, *, model: str | None, cursors: Sequence[SeatCursor]
    ) -> SeatChoice:
        # A pin bypasses weight entirely, so the cursors are returned exactly as stored; the
        # shape stays uniform for the caller, which persists whatever it gets back.
        return SeatChoice(
            engine_id=engine_id, seat=self._seat(engine_id, model), cursors=tuple(cursors)
        )

    @staticmethod
    def _seat(engine_id: str, model: str | None) -> str:
        slug = SeatSlug()
        return slug.of(model) if model is not None else slug.of_paid(engine_id)

    @staticmethod
    def _seed(
        cursors: Sequence[SeatCursor],
        candidates: Sequence[RouteCandidate],
        default_adapter: str,
    ) -> tuple[dict[str, SeatCursor], dict[str, int]]:
        by_id = {cursor.engine_id: cursor for cursor in cursors}
        order: dict[str, int] = {cursor.engine_id: cursor.order for cursor in cursors}
        next_order = (max(order.values()) + 1) if order else 0
        # default_adapter claims order 0 (ADR-0046 section 1) whenever it is a candidate never
        # seen before; every other newly-seen candidate is ordered after it, in offered order.
        ordered_ids = [c.engine_id for c in candidates]
        if default_adapter in ordered_ids and default_adapter not in order:
            order[default_adapter] = 0
            by_id[default_adapter] = SeatCursor(default_adapter, current=0, order=0)
            next_order = max(next_order, 1)
        for engine_id in ordered_ids:
            if engine_id not in order:
                order[engine_id] = next_order
                by_id[engine_id] = SeatCursor(engine_id, current=0, order=next_order)
                next_order += 1
        return by_id, order

    @staticmethod
    def _advance(by_id: dict[str, SeatCursor], offered: Mapping[str, int]) -> str:
        total = sum(offered.values())
        for engine_id, weight in offered.items():
            state = by_id[engine_id]
            by_id[engine_id] = SeatCursor(
                engine_id, current=state.current + weight, order=state.order
            )
        winner = max(
            (eid for eid in offered if offered[eid] > 0),
            key=lambda eid: (by_id[eid].current, -by_id[eid].order),
        )
        won = by_id[winner]
        by_id[winner] = SeatCursor(winner, current=won.current - total, order=won.order)
        return winner


SEAT_CHOOSER: Final[SeatChooserInterface] = SeatChooser()
"""The shared instance. Annotated with the interface so `mypy --strict` checks the class
against its seam."""
