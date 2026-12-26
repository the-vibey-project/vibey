# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Bootstrap` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.codexloop.models.doctor_report import DoctorReport
    from vibey.application.codexloop.models.runner_context import RunnerContext
    from vibey.bootstrap.codexloop.services.interfaces.drain_control_interface import (
        DrainControlInterface,
    )
    from vibey.domain.codexloop.models.log_plan import LogPlan
    from vibey.domain.codexloop.models.plan_windows import PlanWindows
    from vibey.domain.codexloop.models.save_point_ref import SavePointRef
    from vibey.domain.codexloop.models.unwind_result import UnwindResult


@runtime_checkable
class BootstrapInterface(Protocol):
    @staticmethod
    def current_drain() -> DrainControlInterface | None: ...

    @staticmethod
    def register_drain(control: Any = ...) -> DrainControlInterface:
        """Install the process-wide drain. Pass a control to replace; omit to reuse."""
        ...

    @staticmethod
    def clear_drain() -> None:
        """Forget the process-wide drain."""
        ...

    @staticmethod
    def build_runner(
        config: Any = ...,
        *,
        transport: str = ...,
        cwd: Path | None = ...,
        flags: Mapping[str, object] | None = ...,
        ensure_run: bool = ...,
        run_id: str | None = ...,
        probe_transport: Any = ...,
    ) -> RunnerContext:
        """Wire ports for one CLI invocation. ``cli/`` must not import infrastructure."""
        ...

    @staticmethod
    def list_run_records(cwd: Path | None = ...) -> list[dict[str, Any]]: ...

    @staticmethod
    def read_run_record(
        run_id: str | None = ..., *, cwd: Path | None = ...
    ) -> dict[str, Any] | None: ...

    @staticmethod
    def read_run_events(run_id: str | None = ..., *, cwd: Path | None = ...) -> str: ...

    @staticmethod
    def enqueue_run_control(
        command: Any, *, run_id: str | None = ..., cwd: Path | None = ...
    ) -> Path: ...

    @staticmethod
    def run_doctor_checks(*, cwd: Path | None = ...) -> DoctorReport: ...

    @staticmethod
    def read_capacity_windows(
        *, cwd: Path | None = ..., read_rollout: Any = ...
    ) -> PlanWindows | None: ...

    @staticmethod
    def read_run_state(
        run_id: str | None = ..., *, cwd: Path | None = ...
    ) -> dict[str, object]: ...

    @staticmethod
    def run_is_live(
        run_id: str | None = ..., *, cwd: Path | None = ..., read_record: Any = ...
    ) -> bool: ...

    @staticmethod
    def list_savepoints(
        run_id: str | None = ..., *, cwd: Path | None = ...
    ) -> list[SavePointRef]: ...

    @staticmethod
    def create_savepoint(
        *,
        label: str = ...,
        run_id: str | None = ...,
        cwd: Path | None = ...,
        attempt: int | None = ...,
        summary: str = ...,
    ) -> SavePointRef | None: ...

    @staticmethod
    def unwind_savepoint(
        to: str,
        *,
        run_id: str | None = ...,
        cwd: Path | None = ...,
        backup: bool = ...,
        run_is_live: Any = ...,
        store_factory: Any = ...,
    ) -> UnwindResult: ...

    @staticmethod
    def take_snapshot(
        *, run_id: str | None = ..., cwd: Path | None = ..., name: str | None = ...
    ) -> Path: ...

    @staticmethod
    def restore_run_snapshot(
        name: str, *, run_id: str | None = ..., cwd: Path | None = ...
    ) -> None: ...

    @staticmethod
    def build_api_typer_app() -> Any:
        """Compose the generated ``codexloop api`` Typer sub-app (M4)."""
        ...

    @staticmethod
    def run_stream_ui_for_events(path: Path, *, run_ui: Any = ...) -> None:
        """Launch the optional Textual stream UI against an events JSONL file."""
        ...

    @staticmethod
    def events_path_for_run(run_id: str | None = ..., *, cwd: Path | None = ...) -> Path: ...

    @staticmethod
    def configure_cli_logging(*, plan: LogPlan, log_file: Path | None = ...) -> None:
        """Apply the resolved -v / -q / --log-level plan to this process."""
        ...
