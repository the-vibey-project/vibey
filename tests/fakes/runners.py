# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory fakes for the ports the loop runners share (#468)."""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from tests.fakes.system import FakeClock


class FakeSleeper:
    """Implements `SleeperInterface` by moving a `FakeClock` forward."""

    def __init__(self, clock: FakeClock | None = None) -> None:
        self.clock = clock or FakeClock()
        self.slept: list[datetime] = []

    async def sleep_until(self, instant: datetime) -> None:
        if instant.utcoffset() is None:
            raise ValueError("a sleeper wakes at instants with a timezone")
        if instant > self.clock.now():
            self.clock.set(instant)
        self.slept.append(instant)


class RecordingStreamUi:
    """Implements `StreamUiInterface`. Each callback is kept as `(name, arguments)`."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.closed = False

    def on_delta(self, text: str, *, turn_id: str, seq: int) -> None:
        self._record("on_delta", text=text, turn_id=turn_id, seq=seq)

    def on_turn_boundary(self, *, turn_id: str, attempt: int) -> None:
        self._record("on_turn_boundary", turn_id=turn_id, attempt=attempt)

    def on_prompt(self, text: str) -> None:
        self._record("on_prompt", text=text)

    def on_assistant(self, text: str) -> None:
        self._record("on_assistant", text=text)

    def on_tool(self, name: str, summary: str) -> None:
        self._record("on_tool", name=name, summary=summary)

    def on_status(self, state: dict[str, Any]) -> None:
        self._record("on_status", state=dict(state))

    def close(self) -> None:
        self.closed = True

    def _record(self, callback: str, **arguments: Any) -> None:
        if self.closed:
            raise RuntimeError("stream ui closed")
        self.calls.append((callback, arguments))


class InMemoryControlChannel[CommandT]:
    """Implements `ControlInboxInterface` and `RunControlInterface` over one queue."""

    def __init__(self) -> None:
        self._pending: list[CommandT] = []
        self._enqueued = 0

    def enqueue(self, command: CommandT) -> Path:
        slot = Path("inbox") / str(self._enqueued)
        self._enqueued += 1
        self._pending.append(command)
        return slot

    def poll(self) -> Sequence[Any]:
        drained, self._pending = self._pending, []
        return drained


class InMemoryStateBus:
    """Implements `StateBusInterface`."""

    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, object]]] = []

    def publish(self, event_type: str, payload: Mapping[str, object]) -> None:
        self.events.append((event_type, copy.deepcopy(dict(payload))))


class InMemoryRunStateStore:
    """Implements `RunStateStoreInterface`. What goes in and what comes out are copies."""

    def __init__(self) -> None:
        self._runs: dict[str, dict[str, object]] = {}

    def save(self, run_id: str, state: Mapping[str, object]) -> None:
        self._runs[run_id] = copy.deepcopy(dict(state))

    def load(self, run_id: str) -> dict[str, object] | None:
        return copy.deepcopy(self._runs.get(run_id))


class InMemorySessionLock:
    """Implements `SessionLockInterface`."""

    def __init__(self) -> None:
        self._held: set[str] = set()

    def acquire(self, key: str) -> bool:
        if key in self._held:
            return False
        self._held.add(key)
        return True

    def release(self, key: str) -> None:
        self._held.discard(key)
