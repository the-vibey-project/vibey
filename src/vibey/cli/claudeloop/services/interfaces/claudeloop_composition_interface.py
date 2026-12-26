# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ClaudeloopComposition` offers: the collaborators a claudeloop command reads."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from pathlib import Path


@runtime_checkable
class ClaudeloopCompositionInterface(Protocol):
    """Each attribute is a call a command makes; production is the default."""

    configure_logging: Callable[..., None]
    load_config: Callable[..., Any]
    parse_plan_file: Callable[[Path], Any]
    build_runner: Callable[..., Any]
    run_from_plan_file: Callable[..., Awaitable[Any]]
    run_stream_ui: Callable[..., None]
    start_ui_thread: Callable[[Callable[[], None]], None]
    build_session_catalog: Callable[[], Any]
    resolve_most_recent: Callable[..., Any]
    check_resume_backend: Callable[..., None]
    resume_explicit: Callable[..., Awaitable[Any]]
    build_doctor_environment: Callable[[], Any]
    run_doctor: Callable[..., list[Any]]
    list_savepoints: Callable[..., list[dict[str, Any]]]
    unwind_savepoint: Callable[..., dict[str, Any]]
    watch_bus: Callable[..., None]
    dump_transcript: Callable[..., None]
    stdout_isatty: Callable[[], bool] | None
    get_resource_store: Callable[..., Any]
    research_status: Callable[..., list[dict[str, Any]]]
    copy_response: Callable[..., str]
    locator: Callable[[str], str | None]
    run_process: Callable[..., Any]
    platform: Callable[[], str]
