# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The claudeloop CLI's composition seam: a command reads its collaborators from here, and a
test passes its own through typer's context object (`obj=`)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import typer

from vibey.application.claudeloop.services.run_plan import RunPlan
from vibey.bootstrap.claudeloop.services.runner_context import RunnerContext
from vibey.cli.claudeloop.services.interfaces.claudeloop_composition_interface import (
    ClaudeloopCompositionInterface,
)
from vibey.cli.claudeloop.services.ui_thread import UiThread
from vibey.infrastructure.claudeloop.services.logging import Logging
from vibey.infrastructure.claudeloop.services.runner_config import RunnerConfig
from vibey.infrastructure.claudeloop.services.stream_ui_support import StreamUiSupport


@dataclass(frozen=True)
class ClaudeloopComposition(ClaudeloopCompositionInterface):
    configure_logging: Callable[..., None] = Logging.configure_logging
    load_config: Callable[..., Any] = RunnerConfig.load_config
    parse_plan_file: Callable[..., Any] = RunPlan.parse_plan_file
    build_runner: Callable[..., Any] = RunnerContext.build_runner
    run_from_plan_file: Callable[..., Awaitable[Any]] = RunPlan.run_from_plan_file
    run_stream_ui: Callable[..., None] = StreamUiSupport.run_textual_app
    start_ui_thread: Callable[[Callable[[], None]], None] = UiThread.start

    @classmethod
    def current(cls, ctx: typer.Context) -> ClaudeloopCompositionInterface:
        """The composition the invocation was given, or the production one."""
        return ctx.find_object(cls) or cls()
