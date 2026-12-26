# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The claudeloop CLI's composition seam: a command reads its collaborators from here, and a
test passes its own through typer's context object (`obj=`)."""

from __future__ import annotations

import shutil
import subprocess  # nosec B404 - the default process run for `speak`'s fixed argv
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import typer

from vibey.application.claudeloop.services.doctor_check import DoctorCheck
from vibey.application.claudeloop.services.resume_session import ResumeSession
from vibey.application.claudeloop.services.run_plan import RunPlan
from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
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
    build_session_catalog: Callable[[], Any] = RunnerContext.build_session_catalog
    resolve_most_recent: Callable[..., Any] = ResumeSession.resolve_most_recent
    check_resume_backend: Callable[..., None] = RunnerContext.check_resume_backend
    resume_explicit: Callable[..., Awaitable[Any]] = ResumeSession.resume_explicit
    build_doctor_environment: Callable[[], Any] = RunnerContext.build_doctor_environment
    run_doctor: Callable[..., list[Any]] = DoctorCheck.run_doctor
    list_savepoints: Callable[..., list[dict[str, Any]]] = BootstrapOps.list_savepoints
    unwind_savepoint: Callable[..., dict[str, Any]] = BootstrapOps.unwind_savepoint
    watch_bus: Callable[..., None] = BootstrapOps.watch_bus
    dump_transcript: Callable[..., None] = StreamUiSupport.dump_transcript
    #: None asks `Watch.sys_stdout_isatty`, which cannot be named here: watch imports this.
    stdout_isatty: Callable[[], bool] | None = None
    get_resource_store: Callable[..., Any] = BootstrapOps.get_resource_store
    research_status: Callable[..., list[dict[str, Any]]] = BootstrapOps.research_status
    copy_response: Callable[..., str] = BootstrapOps.copy_response
    locator: Callable[[str], str | None] = shutil.which
    run_process: Callable[..., Any] = subprocess.run
    platform: Callable[[], str] = lambda: sys.platform

    @classmethod
    def current(cls, ctx: typer.Context) -> ClaudeloopCompositionInterface:
        """The composition the invocation was given, or the production one."""
        return ctx.find_object(cls) or cls()
