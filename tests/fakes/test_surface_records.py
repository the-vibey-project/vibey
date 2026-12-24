# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The surface-store contract on the fakes alone, plus their fault injection."""

from datetime import UTC, datetime, timedelta

import pytest

from tests.contracts.test_surface_records_contract import (
    Stores,
    _entry,
    _start,
    test_a_dead_letter_is_recorded_once_per_dedupe_key,
    test_answering_is_once_and_keeps_the_evidence,
    test_finish_done_keeps_the_result_and_other_states_do_not,
    test_limits_and_empty_answerer_are_refused,
    test_recent_orders_newest_first_and_hides_answered,
    test_restart_moves_failed_and_parked_only,
    test_start_is_won_once,
)
from tests.fakes.surface_records import (
    InMemorySurfaceDeadLetterRepository,
    InMemorySurfaceOperationRepository,
)
from tests.fakes.system import FakeClock
from vibey.infrastructure.engine.models.surface_operation_state import SurfaceOperationState

__all__ = [
    "test_a_dead_letter_is_recorded_once_per_dedupe_key",
    "test_answering_is_once_and_keeps_the_evidence",
    "test_finish_done_keeps_the_result_and_other_states_do_not",
    "test_limits_and_empty_answerer_are_refused",
    "test_recent_orders_newest_first_and_hides_answered",
    "test_restart_moves_failed_and_parked_only",
    "test_start_is_won_once",
]


@pytest.fixture
def stores() -> Stores:
    return Stores(InMemorySurfaceOperationRepository(), InMemorySurfaceDeadLetterRepository())


async def test_fail_next_raises_once_and_changes_nothing(stores: Stores) -> None:
    stores.operations.fail_next(ConnectionError("down"))
    with pytest.raises(ConnectionError):
        await _start(stores, "op-1")
    assert await stores.operations.get("docs", "op-1") is None
    assert await _start(stores, "op-1") is True

    stores.dead.fail_next(ConnectionError("down"))
    with pytest.raises(ConnectionError):
        await stores.dead.record(_entry("k"))
    assert await stores.dead.recent() == ()
    assert await stores.dead.record(_entry("k")) is True


async def test_timestamps_come_from_the_injected_clock() -> None:
    start = datetime(2026, 2, 1, tzinfo=UTC)
    clock = FakeClock(start)
    stores = Stores(
        InMemorySurfaceOperationRepository(clock), InMemorySurfaceDeadLetterRepository(clock)
    )
    await _start(stores, "op-1")
    clock.advance(timedelta(minutes=1))
    await stores.dead.record(_entry("k"))
    await stores.operations.finish(surface="docs", op_id="op-1", state=SurfaceOperationState.FAILED)

    found = await stores.operations.get("docs", "op-1")
    (letter,) = await stores.dead.recent()
    assert (found.created_at, found.updated_at) == (start, start + timedelta(minutes=1))
    assert letter.recorded_at == start + timedelta(minutes=1)
