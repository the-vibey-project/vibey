# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CodexloopComposition` offers: the collaborators a codexloop command reads."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CodexloopCompositionInterface(Protocol):
    """Each attribute is a call a command makes; production is the default."""

    read_capacity_windows: Callable[..., Any]
    run_doctor_checks: Callable[..., Any]
    read_run_state: Callable[..., Any]
    run_is_live: Callable[..., bool]
    events_path_for_run: Callable[..., Any]
    run_stream_ui_for_events: Callable[..., None]
    sleep: Callable[[float], None]
    enqueue_run_control: Callable[..., Any]
    list_savepoints: Callable[..., Any]
    create_savepoint: Callable[..., Any]
    unwind_savepoint: Callable[..., Any]
    take_snapshot: Callable[..., Any]
    restore_run_snapshot: Callable[..., None]
