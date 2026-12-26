# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import anyio

from vibey.application.codexloop.models.doctor_report import DoctorReport
from vibey.application.codexloop.models.runner_context import RunnerContext
from vibey.application.codexloop.services.doctor import Doctor
from vibey.application.codexloop.services.interfaces.agent_gateway_interface import (
    AgentGatewayInterface,
)
from vibey.application.codexloop.services.interfaces.capacity_probe_interface import (
    CapacityProbeInterface,
)
from vibey.application.codexloop.services.interfaces.run_event_sink_interface import (
    RunEventSinkInterface,
)
from vibey.application.codexloop.services.interfaces.run_snapshot_sink_interface import (
    RunSnapshotSinkInterface,
)
from vibey.application.codexloop.services.run_control_support import RunControlSupport
from vibey.bootstrap.codexloop.services._json_thread_catalog import _JsonThreadCatalog
from vibey.bootstrap.codexloop.services.drain_control import DrainControl
from vibey.bootstrap.codexloop.services.interfaces.bootstrap_interface import BootstrapInterface
from vibey.domain.codexloop.models.budget import Budget
from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.models.log_plan import LogPlan
from vibey.domain.codexloop.models.plan_windows import PlanWindows
from vibey.domain.codexloop.models.save_point_ref import SavePointRef
from vibey.domain.codexloop.models.unwind_result import UnwindResult
from vibey.domain.codexloop.models.wait_config import WaitConfig
from vibey.domain.codexloop.services.adaptive_wait_policy import AdaptiveWaitPolicy
from vibey.domain.codexloop.services.control_support import ControlSupport
from vibey.domain.codexloop.services.handoff_marker import HandoffMarker
from vibey.infrastructure.codexloop.controllers.binder_support import BinderSupport
from vibey.infrastructure.codexloop.repositories.file_run_state_store import FileRunStateStore
from vibey.infrastructure.codexloop.repositories.git_save_point_store import GitSavePointStore
from vibey.infrastructure.codexloop.services.advisory_file_lock import AdvisoryFileLock
from vibey.infrastructure.codexloop.services.anyio_sleeper import AnyioSleeper
from vibey.infrastructure.codexloop.services.app_server_client import AppServerClient
from vibey.infrastructure.codexloop.services.codex_doctor_environment import CodexDoctorEnvironment
from vibey.infrastructure.codexloop.services.codex_exec_gateway import CodexExecGateway
from vibey.infrastructure.codexloop.services.codexloop_gateway import CodexloopGateway
from vibey.infrastructure.codexloop.services.codexloop_snapshot import CodexloopSnapshot
from vibey.infrastructure.codexloop.services.command_notifier import CommandNotifier
from vibey.infrastructure.codexloop.services.composite_capacity_probe import CompositeCapacityProbe
from vibey.infrastructure.codexloop.services.composite_run_control import CompositeRunControl
from vibey.infrastructure.codexloop.services.exec_capacity_probe import ExecCapacityProbe
from vibey.infrastructure.codexloop.services.exec_opts import ExecOpts
from vibey.infrastructure.codexloop.services.file_run_control import FileRunControl
from vibey.infrastructure.codexloop.services.jsonl_run_event_sink import JsonlRunEventSink
from vibey.infrastructure.codexloop.services.logging_progress_reporter import (
    LoggingProgressReporter,
)
from vibey.infrastructure.codexloop.services.logging_support import LoggingSupport
from vibey.infrastructure.codexloop.services.rollout import Rollout
from vibey.infrastructure.codexloop.services.run_dir_snapshot_sink import RunDirSnapshotSink
from vibey.infrastructure.codexloop.services.run_directory import RunDirectory
from vibey.infrastructure.codexloop.services.runner_config import RunnerConfig
from vibey.infrastructure.codexloop.services.scripted_support import ScriptedSupport
from vibey.infrastructure.codexloop.services.state_bus_support import StateBusSupport
from vibey.infrastructure.codexloop.services.stream_ui_app import StreamUiApp
from vibey.infrastructure.codexloop.services.system_clock import SystemClock


class Bootstrap(BootstrapInterface):
    """Composition root — the only module permitted to import every onion layer."""

    _ACTIVE_DRAIN: DrainControl | None = None

    @staticmethod
    def current_drain() -> DrainControl | None:
        return Bootstrap._ACTIVE_DRAIN

    @staticmethod
    def register_drain(control: DrainControl | None = None) -> DrainControl:
        """Install the process-wide drain. Pass a control to replace; omit to reuse."""
        pass
        if control is not None:
            Bootstrap._ACTIVE_DRAIN = control
            return control
        if Bootstrap._ACTIVE_DRAIN is None:
            Bootstrap._ACTIVE_DRAIN = DrainControl()
        return Bootstrap._ACTIVE_DRAIN

    @staticmethod
    def clear_drain() -> None:
        """Forget the process-wide drain; the next `register_drain()` makes a new one."""
        Bootstrap._ACTIVE_DRAIN = None

    @staticmethod
    def _select_gateway(
        transport: str,
        *,
        cwd: Path,
        config: RunnerConfig,
        event_sink: RunEventSinkInterface | None = None,
        probe_transport: Callable[..., Any] | None = None,
    ) -> AgentGatewayInterface:
        opts = ExecOpts(
            prompt="",
            model=config.model,
            add_dirs=config.add_dirs,
            network_access=config.network_access,
        )
        if transport == "app-server":
            if config.network_access:
                print(
                    "codexloop: network access requires exec transport; using exec",
                    file=sys.stderr,
                )
                return CodexExecGateway(cwd=cwd, opts=opts, event_sink=event_sink)

            async def _probe() -> tuple[AgentGatewayInterface | None, str | None]:
                probe = probe_transport or CodexloopGateway.probe_app_server_transport
                return await probe(cwd=cwd)

            gateway, reason = anyio.run(_probe)
            if gateway is not None:
                return gateway
            if reason:
                print(f"codexloop: {reason}", file=sys.stderr)
            return CodexExecGateway(
                cwd=cwd,
                opts=opts,
                event_sink=event_sink,
            )
        if transport != "exec":
            raise ConfigurationError(f"unknown transport {transport!r}")
        return CodexExecGateway(
            cwd=cwd,
            opts=opts,
            event_sink=event_sink,
        )

    @staticmethod
    def build_runner(
        config: RunnerConfig | None = None,
        *,
        transport: str = "exec",
        cwd: Path | None = None,
        flags: Mapping[str, object] | None = None,
        ensure_run: bool = True,
        run_id: str | None = None,
        probe_transport: Callable[..., Any] | None = None,
    ) -> RunnerContext:
        """Wire ports for one CLI invocation. ``cli/`` must not import infrastructure."""
        cwd = Path.cwd() if cwd is None else cwd
        if config is None:
            config = RunnerConfig.load_config(cwd=cwd, flags=flags)

        LoggingSupport.configure_logging(
            level=config.log_level,
            json_logs=config.json_logs,
            log_file=Path(config.log_file) if config.log_file else None,
        )

        runs_root = RunDirectory.runs_root_for(cwd)
        rundir: RunDirectory | None = (
            RunDirectory.create(runs_root, run_id=run_id) if ensure_run else None
        )
        clock = SystemClock()

        def write_artifact(name: str, content: str) -> None:
            if rundir is None:
                return
            (rundir.root / name).write_text(content, encoding="utf-8")

        app_server = AppServerClient(cwd=cwd)
        gateway: AgentGatewayInterface
        probe: CapacityProbeInterface
        scripted = ScriptedSupport.resolve_test_agent_from_env()

        # Create event sink if we have a run directory
        event_sink: RunEventSinkInterface | None = None
        snapshot_sink: RunSnapshotSinkInterface | None = None
        if rundir is not None:
            rundir.update_meta(
                {
                    "sandbox_mode": "workspace-write",
                    "network_access": config.network_access,
                }
            )
            event_sink = JsonlRunEventSink(rundir.events_path)
            snapshot_sink = RunDirSnapshotSink(rundir.snapshots)

        if scripted is not None:
            gateway, probe = scripted
            wait_policy = AdaptiveWaitPolicy(
                WaitConfig(
                    jitter_ratio=0.0,
                    quota_probe_base=timedelta(milliseconds=50),
                    quota_probe_ceiling=timedelta(milliseconds=200),
                    window_probe_interval=timedelta(milliseconds=50),
                    throttle_ceiling=timedelta(milliseconds=200),
                    aggressive_ceiling=timedelta(milliseconds=200),
                    transient_ceiling=timedelta(milliseconds=200),
                    backoff_base=timedelta(milliseconds=50),
                    grace=timedelta(0),
                ),
                rand=lambda: 0.0,
            )
        else:
            gateway = Bootstrap._select_gateway(
                transport,
                cwd=cwd,
                config=config,
                event_sink=event_sink,
                probe_transport=probe_transport,
            )
            probe = CompositeCapacityProbe(
                ExecCapacityProbe(cwd=cwd),
                app_server=app_server.read_rate_limits,
                rollout=Rollout.read_rollout_rate_limits,
            )
            wait_policy = AdaptiveWaitPolicy(WaitConfig())

        drain = Bootstrap.register_drain()
        if rundir is not None:
            inbox = FileRunControl(rundir.inbox)
            control: DrainControl | CompositeRunControl = CompositeRunControl(drain, inbox)

            def handoff_writer(marker: HandoffMarker) -> None:
                RunDirectory.write_handoff_marker(rundir.root, marker)

            handoff_marker_writer: Callable[[HandoffMarker], None] | None = handoff_writer
        else:
            control = drain
            handoff_marker_writer = None

        return RunnerContext(
            clock=clock,
            sleeper=AnyioSleeper(clock),
            gateway=gateway,
            probe=probe,
            store=FileRunStateStore(runs_root),
            control=control,
            catalog=_JsonThreadCatalog(cwd / ".codexloop" / "threads.json"),
            lock=AdvisoryFileLock(cwd / ".codexloop" / "locks"),
            write_artifact=write_artifact,
            notifier=CommandNotifier(config.notify_command),
            reporter=LoggingProgressReporter(),
            budget=Budget(max_turns=config.max_turns, max_dollars=None, max_wall_clock=None),
            wait_policy=wait_policy,
            max_wait=config.max_wait,
            handoff_marker_writer=handoff_marker_writer,
            snapshot_sink=snapshot_sink,
            event_sink=event_sink,
            run_id=rundir.run_id if rundir is not None else "anonymous",
            cwd=str(cwd),
            model=config.model or "codex-default",
        )

    @staticmethod
    def list_run_records(cwd: Path | None = None) -> list[dict[str, Any]]:
        root = RunDirectory.runs_root_for(Path.cwd() if cwd is None else cwd)
        if not root.is_dir():
            return []
        return [
            Bootstrap._record_from_dir(child) for child in sorted(root.iterdir()) if child.is_dir()
        ]

    @staticmethod
    def _latest_run_key(record: dict[str, Any]) -> datetime:
        meta = record.get("meta")
        if isinstance(meta, dict):
            raw = meta.get("started_at")
            if isinstance(raw, str):
                try:
                    return datetime.fromisoformat(raw)
                except ValueError:
                    pass
        try:
            return datetime.fromtimestamp(Path(str(record["root"])).stat().st_mtime, tz=UTC)
        except OSError:
            return datetime.min.replace(tzinfo=UTC)

    @staticmethod
    def read_run_record(
        run_id: str | None = None, *, cwd: Path | None = None
    ) -> dict[str, Any] | None:
        records = Bootstrap.list_run_records(cwd)
        if not records:
            return None
        if run_id is None:
            return max(records, key=Bootstrap._latest_run_key)
        for record in records:
            if record["run_id"] == run_id:
                return record
        return None

    @staticmethod
    def read_run_events(run_id: str | None = None, *, cwd: Path | None = None) -> str:
        record = Bootstrap.read_run_record(run_id, cwd=cwd)
        if record is None:
            return ""
        events_path = Path(str(record["root"])) / "events.jsonl"
        if not events_path.is_file():
            return ""
        return events_path.read_text(encoding="utf-8")

    @staticmethod
    def _record_from_dir(root: Path) -> dict[str, Any]:
        meta: dict[str, Any] = {}
        state: dict[str, Any] = {}
        meta_path = root / "meta.json"
        state_path = root / "state.json"
        if meta_path.is_file():
            loaded = json.loads(meta_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                meta = loaded
        if state_path.is_file():
            loaded = json.loads(state_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                state = loaded
        return {"run_id": root.name, "root": str(root), "meta": meta, "state": state}

    @staticmethod
    def _run_directory(run_id: str | None = None, *, cwd: Path | None = None) -> RunDirectory:
        record = Bootstrap.read_run_record(run_id, cwd=cwd)
        if record is None:
            raise ConfigurationError("no run found — start one with `codexloop run` first")
        directory = RunDirectory(Path(str(record["root"])))
        directory.ensure_layout()
        return directory

    @staticmethod
    def enqueue_run_control(
        command: ControlSupport.ControlCommand,
        *,
        run_id: str | None = None,
        cwd: Path | None = None,
    ) -> Path:
        directory = Bootstrap._run_directory(run_id, cwd=cwd)
        return RunControlSupport.enqueue_control(FileRunControl(directory.inbox), command)

    @staticmethod
    def run_doctor_checks(*, cwd: Path | None = None) -> DoctorReport:
        root = Path.cwd() if cwd is None else cwd
        env = CodexDoctorEnvironment(
            rollout_live=lambda: (Path.home() / ".codex").is_dir(),
        )
        return Doctor.run_doctor(env, cwd=root)

    @staticmethod
    def read_capacity_windows(
        *,
        cwd: Path | None = None,
        read_rollout: Callable[[], PlanWindows | None] | None = None,
    ) -> PlanWindows | None:
        del cwd
        return (read_rollout or Rollout.read_rollout_rate_limits)()

    @staticmethod
    def read_run_state(run_id: str | None = None, *, cwd: Path | None = None) -> dict[str, object]:
        record = Bootstrap.read_run_record(run_id, cwd=cwd)
        if record is None:
            return {}
        return StateBusSupport.read_state(Path(str(record["root"])) / "state.json")

    @staticmethod
    def run_is_live(
        run_id: str | None = None,
        *,
        cwd: Path | None = None,
        read_record: Callable[..., dict[str, Any] | None] | None = None,
    ) -> bool:
        record = (read_record or Bootstrap.read_run_record)(run_id, cwd=cwd)
        if record is None:
            return False
        meta = record.get("meta")
        if not isinstance(meta, dict):
            return False
        pid = meta.get("pid")
        if not isinstance(pid, int):
            return False
        try:
            os.kill(pid, 0)
        except OSError:
            return False
        return True

    @staticmethod
    def list_savepoints(
        run_id: str | None = None, *, cwd: Path | None = None
    ) -> list[SavePointRef]:
        root = Path.cwd() if cwd is None else cwd
        directory = Bootstrap._run_directory(run_id, cwd=root)
        store = GitSavePointStore(cwd=root, index_path=directory.savepoints_path)
        return store.list_points(directory.run_id)

    @staticmethod
    def create_savepoint(
        *,
        label: str = "manual",
        run_id: str | None = None,
        cwd: Path | None = None,
        attempt: int | None = None,
        summary: str = "",
    ) -> SavePointRef | None:
        root = Path.cwd() if cwd is None else cwd
        directory = Bootstrap._run_directory(run_id, cwd=root)
        store = GitSavePointStore(cwd=root, index_path=directory.savepoints_path)
        return store.create(
            run_id=directory.run_id,
            label=label,
            attempt=attempt,
            summary=summary,
        )

    @staticmethod
    def unwind_savepoint(
        to: str,
        *,
        run_id: str | None = None,
        cwd: Path | None = None,
        backup: bool = True,
        run_is_live: Callable[..., bool] | None = None,
        store_factory: Callable[..., Any] = GitSavePointStore,
    ) -> UnwindResult:
        root = Path.cwd() if cwd is None else cwd
        directory = Bootstrap._run_directory(run_id, cwd=root)
        if (run_is_live or Bootstrap.run_is_live)(directory.run_id, cwd=root):
            raise ConfigurationError("unwind refuses while a run is live")
        store = store_factory(cwd=root, index_path=directory.savepoints_path)
        unwound: UnwindResult = store.unwind(
            run_id=directory.run_id, to=to, backup=backup, live=False
        )
        return unwound

    @staticmethod
    def take_snapshot(
        *,
        run_id: str | None = None,
        cwd: Path | None = None,
        name: str | None = None,
    ) -> Path:
        root = Path.cwd() if cwd is None else cwd
        directory = Bootstrap._run_directory(run_id, cwd=root)
        stamp = name or datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        dest = directory.snapshots / stamp
        return CodexloopSnapshot.create_snapshot(cwd=root, dest=dest)

    @staticmethod
    def restore_run_snapshot(
        name: str,
        *,
        run_id: str | None = None,
        cwd: Path | None = None,
    ) -> None:
        root = Path.cwd() if cwd is None else cwd
        directory = Bootstrap._run_directory(run_id, cwd=root)
        CodexloopSnapshot.restore_snapshot(snapshot=directory.snapshots / name, cwd=root)

    @staticmethod
    def build_api_typer_app() -> Any:
        """Compose the generated ``codexloop api`` Typer sub-app (M4)."""
        return BinderSupport.build_api_typer_app()

    @staticmethod
    def run_stream_ui_for_events(
        path: Path, *, run_ui: Callable[[Path], None] | None = None
    ) -> None:
        """Launch the optional Textual stream UI against an events JSONL file."""
        (run_ui or StreamUiApp.run_stream_ui)(path)

    @staticmethod
    def events_path_for_run(run_id: str | None = None, *, cwd: Path | None = None) -> Path:
        return Bootstrap._run_directory(run_id, cwd=cwd).events_path

    @staticmethod
    def configure_cli_logging(*, plan: LogPlan, log_file: Path | None = None) -> None:
        """Apply the resolved -v / -q / --log-level plan to this process."""
        LoggingSupport.configure_logging(level=plan.level, log_file=log_file)
        LoggingSupport.apply_third_party_level(plan)
