# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The codexloop CLI's composition seam: a command reads its collaborators from here, and a
test passes its own through typer's context object (`obj=`)."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import typer

from vibey.bootstrap.codexloop.services.bootstrap import Bootstrap
from vibey.cli.codexloop.services.interfaces.codexloop_composition_interface import (
    CodexloopCompositionInterface,
)


@dataclass(frozen=True)
class CodexloopComposition(CodexloopCompositionInterface):
    read_capacity_windows: Callable[..., Any] = field(
        default_factory=lambda: Bootstrap.read_capacity_windows
    )
    run_doctor_checks: Callable[..., Any] = field(
        default_factory=lambda: Bootstrap.run_doctor_checks
    )
    read_run_state: Callable[..., Any] = field(default_factory=lambda: Bootstrap.read_run_state)
    run_is_live: Callable[..., bool] = field(default_factory=lambda: Bootstrap.run_is_live)
    events_path_for_run: Callable[..., Any] = field(
        default_factory=lambda: Bootstrap.events_path_for_run
    )
    run_stream_ui_for_events: Callable[..., None] = field(
        default_factory=lambda: Bootstrap.run_stream_ui_for_events
    )
    sleep: Callable[[float], None] = time.sleep
    enqueue_run_control: Callable[..., Any] = field(
        default_factory=lambda: Bootstrap.enqueue_run_control
    )
    list_savepoints: Callable[..., Any] = field(default_factory=lambda: Bootstrap.list_savepoints)
    create_savepoint: Callable[..., Any] = field(default_factory=lambda: Bootstrap.create_savepoint)
    unwind_savepoint: Callable[..., Any] = field(default_factory=lambda: Bootstrap.unwind_savepoint)
    take_snapshot: Callable[..., Any] = field(default_factory=lambda: Bootstrap.take_snapshot)
    restore_run_snapshot: Callable[..., None] = field(
        default_factory=lambda: Bootstrap.restore_run_snapshot
    )

    @classmethod
    def current(cls, ctx: typer.Context) -> CodexloopCompositionInterface:
        """The composition the invocation was given, or the production one."""
        return ctx.find_object(cls) or cls()
