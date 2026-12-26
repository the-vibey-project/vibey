# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The runner family's in-memory fakes behave as the real ports promise."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tests.fakes.runners import (
    FakeSleeper,
    InMemoryControlChannel,
    InMemoryRunStateStore,
    InMemorySessionLock,
    InMemoryStateBus,
    RecordingStreamUi,
)
from tests.fakes.system import FakeClock


async def test_sleeping_advances_the_linked_clock_and_never_backwards() -> None:
    clock = FakeClock()
    sleeper = FakeSleeper(clock)
    later = clock.now() + timedelta(hours=1)

    await sleeper.sleep_until(later)
    await sleeper.sleep_until(later - timedelta(minutes=30))

    assert clock.now() == later
    assert sleeper.slept == [later, later - timedelta(minutes=30)]
    with pytest.raises(ValueError, match="timezone"):
        await sleeper.sleep_until(datetime(2026, 1, 2))


def test_the_stream_ui_records_each_callback_and_refuses_use_after_close() -> None:
    ui = RecordingStreamUi()
    ui.on_delta("a", turn_id="t", seq=0)
    ui.on_turn_boundary(turn_id="t", attempt=1)
    ui.on_prompt("p")
    ui.on_assistant("x")
    ui.on_tool("Read", "f")
    ui.on_status({"at": datetime(2026, 1, 1, tzinfo=UTC).year})
    ui.close()

    assert [name for name, _ in ui.calls] == [
        "on_delta",
        "on_turn_boundary",
        "on_prompt",
        "on_assistant",
        "on_tool",
        "on_status",
    ]
    assert ui.calls[0][1] == {"text": "a", "turn_id": "t", "seq": 0}
    assert ui.closed
    with pytest.raises(RuntimeError, match="stream ui closed"):
        ui.on_prompt("late")


def test_commands_are_drained_once_in_the_order_they_were_enqueued() -> None:
    channel: InMemoryControlChannel[str] = InMemoryControlChannel()

    assert channel.enqueue("stop") == Path("inbox/0")
    assert channel.enqueue("wake") == Path("inbox/1")
    assert channel.poll() == ["stop", "wake"]
    assert channel.poll() == []
    assert channel.enqueue("stop") == Path("inbox/2")


def test_the_state_bus_keeps_a_copy_of_each_event() -> None:
    bus = InMemoryStateBus()
    payload: dict[str, object] = {"turn": 1}
    bus.publish("turn", payload)
    payload["turn"] = 2

    assert bus.events == [("turn", {"turn": 1})]


def test_a_saved_run_state_is_isolated_from_the_caller() -> None:
    store = InMemoryRunStateStore()
    state: dict[str, object] = {"files": ["a"]}
    store.save("run", state)
    state["files"].append("b")  # type: ignore[attr-defined]
    loaded = store.load("run")
    assert loaded == {"files": ["a"]}
    loaded["files"].append("c")

    assert store.load("run") == {"files": ["a"]}
    assert store.load("missing") is None


def test_a_held_lock_is_refused_until_released() -> None:
    lock = InMemorySessionLock()

    assert lock.acquire("s")
    assert not lock.acquire("s")
    lock.release("s")
    lock.release("never held")
    assert lock.acquire("s")
