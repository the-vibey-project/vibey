# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Heartbeat` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import threading
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class HeartbeatInterface(Protocol):
    @staticmethod
    def record_message_settled(lock: AbstractContextManager[Any] | None = None) -> None:
        """Stamp the last-settled time. Best-effort, never raises."""
        ...

    @staticmethod
    def record_consumer_iteration(lock: AbstractContextManager[Any] | None = None) -> None:
        """Stamp the last-iteration time. Best-effort, never raises."""
        ...

    @staticmethod
    def metrics_snapshot() -> dict[str, Any]:
        """For /api/metrics endpoints."""
        ...

    @staticmethod
    def start_heartbeat(
        stop_event: threading.Event,
        *,
        interval_seconds: float | None = ...,
        snapshot_fn: Callable[[], dict[str, Any]] | None = ...,
    ) -> threading.Thread:
        """Spawn a daemon thread emitting periodic heartbeat logs."""
        ...

    @staticmethod
    def start_consumer_watchdog(
        stop_event: threading.Event,
        *,
        interval_seconds: float | None = ...,
        silence_threshold_seconds: float | None = ...,
        resilence_window_seconds: float | None = ...,
        iteration_age: Callable[[], float | None] | None = None,
    ) -> threading.Thread:
        """Spawn a daemon thread that alerts when consumer iteration stalls."""
        ...

    @staticmethod
    def start_background_monitors(stop_event: threading.Event) -> list[threading.Thread]:
        """Spawn both heartbeat + watchdog with env defaults."""
        ...

    @staticmethod
    def reset_state() -> None:
        """Test-only. Refuses unless AZURE_BOOTSTRAP_ALLOW_RESET=1."""
        ...
