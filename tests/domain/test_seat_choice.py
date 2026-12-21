# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The loop's own smooth weighted round robin (ADR-0046 sections 1-2, ADR-0005)."""

from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.route_candidate import RouteCandidate
from vibey.domain.engine.models.seat_choice_decision import (
    SeatChoiceDecision,
)
from vibey.domain.engine.models.seat_cursor import SeatCursor
from vibey.domain.engine.services.interfaces.seat_choice_interface import SeatChoiceInterface
from vibey.domain.engine.services.interfaces.seat_chooser_interface import SeatChooserInterface
from vibey.domain.engine.services.seat_choice import SeatChoice
from vibey.domain.engine.services.seat_chooser import SeatChooser

chooser = SeatChooser()
CLAUDE = RouteCandidate("claudeloop", 1)
CODEX = RouteCandidate("codexloop", 1)


def _choose(
    candidates: tuple[RouteCandidate, ...],
    cursors: tuple[SeatCursor, ...] = (),
    *,
    loop: Loop = Loop.PAIDLOOP,
    model: str | None = None,
    pin: str | None = None,
    default: str = "claudeloop",
) -> SeatChoiceDecision:
    return chooser.choose(
        loop_id=loop,
        candidates=candidates,
        cursors=cursors,
        model=model,
        pin=pin,
        default_adapter=default,
    )


def test_the_first_turn_seeds_cursors_in_offered_order() -> None:
    decision = _choose((CLAUDE, CODEX))
    assert decision.choice is not None
    assert decision.choice.engine_id == "claudeloop"
    assert decision.choice.seat == "claudeloop"
    assert [c.order for c in decision.choice.cursors] == [0, 1]
    assert decision.reason == ""


def test_the_default_adapter_wins_ties() -> None:
    decision = _choose((CLAUDE, CODEX), default="codexloop")
    assert decision.choice is not None
    assert decision.choice.engine_id == "codexloop"


def test_a_default_adapter_that_is_not_offered_claims_nothing() -> None:
    decision = _choose((CODEX,), default="claudeloop")
    assert decision.choice is not None
    assert [(c.engine_id, c.order) for c in decision.choice.cursors] == [("codexloop", 0)]


def test_equal_weights_alternate_over_several_turns() -> None:
    cursors: tuple[SeatCursor, ...] = ()
    winners: list[str] = []
    for _ in range(6):
        decision = _choose((CLAUDE, CODEX), cursors)
        assert decision.choice is not None
        winners.append(decision.choice.engine_id)
        cursors = decision.choice.cursors
    assert winners == ["claudeloop", "codexloop"] * 3


def test_a_zero_weight_candidate_never_wins_but_keeps_its_place() -> None:
    zero = RouteCandidate("codexloop", 0)
    cursors: tuple[SeatCursor, ...] = ()
    for _ in range(5):
        decision = _choose((CLAUDE, zero), cursors)
        assert decision.choice is not None
        assert decision.choice.engine_id == "claudeloop"
        cursors = decision.choice.cursors
        parked = next(c for c in cursors if c.engine_id == "codexloop")
        assert (parked.current, parked.order) == (0, 1)


def test_nothing_at_positive_weight_is_unroutable() -> None:
    decision = _choose((RouteCandidate("claudeloop", 0),))
    assert decision.choice is None
    assert decision.reason == "no adapter of paidloop has positive weight"


def test_a_pin_bypasses_weight_and_the_cursor() -> None:
    stored = (SeatCursor("claudeloop", 5, 0), SeatCursor("codexloop", -5, 1))
    decision = _choose((CLAUDE, CODEX), stored, pin="codexloop")
    assert decision.choice is not None
    assert decision.choice.engine_id == "codexloop"
    assert decision.choice.cursors == stored


def test_a_pin_outside_the_offered_candidates_is_unroutable() -> None:
    decision = _choose((CLAUDE,), pin="cursorloop")
    assert decision.choice is None
    assert decision.reason == "pinned engine cursorloop is not offered as a candidate"


def test_the_sovereign_seat_is_the_models_slug() -> None:
    decision = _choose(
        (RouteCandidate("sovereignloop", 1),),
        loop=Loop.SOVEREIGNLOOP,
        model="gpt-oss:20b",
        default="sovereignloop",
    )
    assert decision.choice is not None
    assert decision.choice.seat == "gpt-oss-20b"


def test_the_paid_seat_is_the_engine_id_with_no_model() -> None:
    decision = _choose((CLAUDE,))
    assert decision.choice is not None
    assert decision.choice.seat == "claudeloop"


def test_an_established_cursor_keeps_its_order_across_turns() -> None:
    decision = _choose((CLAUDE, CODEX), (SeatCursor("codexloop", 3, 7),), default="codexloop")
    assert decision.choice is not None
    orders = {c.engine_id: c.order for c in decision.choice.cursors}
    assert orders == {"codexloop": 7, "claudeloop": 8}
    assert [c.order for c in decision.choice.cursors] == [7, 8]


def test_classes_satisfy_their_interfaces() -> None:
    assert isinstance(SeatChooser(), SeatChooserInterface)
    assert isinstance(SeatChoice.seat_chooser(), SeatChooserInterface)
    assert isinstance(SeatCursor("claudeloop", 0, 0), SeatCursor)
    assert isinstance(SeatChoice("claudeloop", "claudeloop", ()), SeatChoiceInterface)
    assert isinstance(SeatChoiceDecision(None, "why"), SeatChoiceDecision)
