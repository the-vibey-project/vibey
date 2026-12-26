# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Ops CLI: stop/prompt/capacity/doctor/savepoints and related commands."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from vibey.application.codexloop.models.doctor_check import DoctorCheck
from vibey.application.codexloop.models.doctor_report import DoctorReport
from vibey.cli.codexloop.controllers.app_support import AppSupport
from vibey.cli.codexloop.services.codexloop_composition import CodexloopComposition
from vibey.domain.codexloop.models.plan_windows import PlanWindows
from vibey.domain.codexloop.models.rate_limit_window import RateLimitWindow
from vibey.domain.codexloop.models.save_point_ref import SavePointRef
from vibey.domain.codexloop.models.unwind_result import UnwindResult
from vibey.infrastructure.codexloop.services.run_directory import RunDirectory

_RUNNER = CliRunner()

OPS = (
    "stop",
    "prompt",
    "capacity",
    "doctor",
    "watch",
    "savepoints",
    "unwind",
    "reset",
    "snapshot",
    "model",
    "effort",
    "approval",
    "sandbox",
    "cwd",
)


def _invoke(*args: str, **seams: object) -> object:
    obj = CodexloopComposition(**seams) if seams else None  # type: ignore[arg-type]
    return _RUNNER.invoke(AppSupport.app, list(args), obj=obj)


def _seed_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> RunDirectory:
    monkeypatch.chdir(tmp_path)
    return RunDirectory.create(RunDirectory.runs_root_for(tmp_path))


def test_help_lists_ops_commands() -> None:
    result = _invoke("--help")
    assert result.exit_code == 0
    for name in OPS:
        assert name in result.output


@pytest.mark.parametrize("name", OPS)
def test_ops_command_help_renders(name: str) -> None:
    result = _invoke(name, "--help")
    assert result.exit_code == 0
    assert "Usage:" in result.output


def test_stop_writes_inbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rundir = _seed_run(tmp_path, monkeypatch)
    result = _invoke("stop")
    assert result.exit_code == 0
    files = list(rundir.inbox.glob("*.json"))
    assert len(files) == 1
    payload = json.loads(files[0].read_text(encoding="utf-8"))
    assert payload == {"kind": "stop"}


def test_prompt_now_writes_inbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rundir = _seed_run(tmp_path, monkeypatch)
    result = _invoke("prompt", "hello", "--now")
    assert result.exit_code == 0
    files = list(rundir.inbox.glob("*.json"))
    assert len(files) == 1
    payload = json.loads(files[0].read_text(encoding="utf-8"))
    assert payload == {"kind": "prompt", "text": "hello", "timing": "now"}


def test_capacity_says_unavailable_honestly(monkeypatch: pytest.MonkeyPatch) -> None:
    def read_capacity_windows_seam() -> object:
        return None

    result = _invoke("capacity", read_capacity_windows=read_capacity_windows_seam)
    assert result.exit_code == 0
    assert "unavailable" in result.output.lower()


def test_capacity_prints_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    windows = PlanWindows(
        primary=RateLimitWindow(used_percent=10.0, window_minutes=300, resets_at=None),
        secondary=None,
        plan_type="plus",
        limit_reached=None,
    )

    def read_capacity_windows_seam() -> object:
        return windows

    result = _invoke("capacity", read_capacity_windows=read_capacity_windows_seam)
    assert result.exit_code == 0
    assert "plus" in result.output
    assert "primary:" in result.output
    assert "secondary: unavailable" in result.output


def test_doctor_prints_auth_and_strategies(monkeypatch: pytest.MonkeyPatch) -> None:
    report = DoctorReport(
        checks=(
            DoctorCheck(name="codex-cli", passed=True, detail="ok"),
            DoctorCheck(name="auth-mode", passed=True, detail="active auth mode: api_key"),
        ),
        auth_mode="api_key",
        probe_strategies={"exec": True, "app-server": False, "rollout": True},
    )

    def run_doctor_checks_seam(cwd=None) -> object:
        return report

    result = _invoke("doctor", run_doctor_checks=run_doctor_checks_seam)
    assert result.exit_code == 0
    assert "auth_mode: api_key" in result.output
    assert "exec=live" in result.output
    assert "app-server=unavailable" in result.output


def test_doctor_exits_1_on_failed_check(monkeypatch: pytest.MonkeyPatch) -> None:
    report = DoctorReport(
        checks=(DoctorCheck(name="codex-cli", passed=False, detail="missing"),),
        auth_mode="none",
        probe_strategies={"exec": True},
    )

    def run_doctor_checks_seam(cwd=None) -> object:
        return report

    result = _invoke("doctor", run_doctor_checks=run_doctor_checks_seam)
    assert result.exit_code == 1


def test_model_queues_set_model(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rundir = _seed_run(tmp_path, monkeypatch)
    result = _invoke("model", "gpt-5")
    assert result.exit_code == 0
    payload = json.loads(next(rundir.inbox.glob("*.json")).read_text(encoding="utf-8"))
    assert payload == {"kind": "set_model", "model": "gpt-5"}


def test_watch_prints_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rundir = _seed_run(tmp_path, monkeypatch)
    rundir.state_path.write_text(json.dumps({"reason": "max_wait"}) + "\n", encoding="utf-8")
    result = _invoke("watch")
    assert result.exit_code == 0
    assert "max_wait" in result.output


def test_watch_exits_when_no_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    def read_run_state_seam(run_id=None) -> object:
        return {}

    result = _invoke("watch", read_run_state=read_run_state_seam)
    assert result.exit_code == 1
    assert "no run state" in result.output


def test_watch_replay_opens_stream_ui(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_run(tmp_path, monkeypatch)
    seen: list[object] = []

    def run_stream_ui_for_events_seam(path) -> object:
        return seen.append(path)

    result = _invoke("watch", "--replay", run_stream_ui_for_events=run_stream_ui_for_events_seam)
    assert result.exit_code == 0
    assert len(seen) == 1


def test_watch_follow_prints_updates_then_exits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_run(tmp_path, monkeypatch)
    states = iter(
        [
            {"phase": "running"},
            {"phase": "running"},
            {"phase": "done"},
        ]
    )
    live = iter([True, True, False])

    def read_run_state_seam(run_id=None) -> object:
        return next(states)

    def run_is_live_seam(run_id=None) -> object:
        return next(live)

    def sleep_seam(_s) -> object:
        return None

    result = _invoke(
        "watch",
        "--follow",
        "--interval",
        "0.1",
        run_is_live=run_is_live_seam,
        read_run_state=read_run_state_seam,
        sleep=sleep_seam,
    )
    assert result.exit_code == 0
    assert result.output.count("running") >= 1
    assert "done" in result.output


def test_watch_follow_exits_when_no_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    def read_run_state_seam(run_id=None) -> object:
        return {}

    def run_is_live_seam(run_id=None) -> object:
        return False

    def sleep_seam(_s) -> object:
        return None

    result = _invoke(
        "watch",
        "--follow",
        run_is_live=run_is_live_seam,
        read_run_state=read_run_state_seam,
        sleep=sleep_seam,
    )
    assert result.exit_code == 1
    assert "no run state" in result.output


def test_effort_approval_sandbox_cwd_queue(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rundir = _seed_run(tmp_path, monkeypatch)
    assert _invoke("effort", "high").exit_code == 0
    assert _invoke("approval", "never").exit_code == 0
    assert _invoke("sandbox", "workspace-write").exit_code == 0
    assert _invoke("cwd", "/tmp/work").exit_code == 0
    kinds = {json.loads(p.read_text(encoding="utf-8"))["kind"] for p in rundir.inbox.glob("*.json")}
    assert kinds == {"set_effort", "set_approval", "set_sandbox", "set_cwd"}


def test_prompt_requires_exactly_one_timing() -> None:
    result = _invoke("prompt", "hi")
    assert result.exit_code == 2
    result = _invoke("prompt", "hi", "--now", "--next-turn")
    assert result.exit_code == 2


def test_savepoints_empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_run(tmp_path, monkeypatch)

    def list_savepoints_seam(run_id=None) -> object:
        return []

    result = _invoke("savepoints", list_savepoints=list_savepoints_seam)
    assert result.exit_code == 0
    assert "no savepoints" in result.output


def test_savepoints_lists_rows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_run(tmp_path, monkeypatch)
    point = SavePointRef(
        n=2,
        sha="deadbeefdeadbeef",
        label="turn",
        ref="refs/codexloop/r/2",
        at=datetime(2026, 1, 1, tzinfo=UTC),
        plan_item=None,
        committed=False,
    )

    def list_savepoints_seam(run_id=None) -> object:
        return [point]

    result = _invoke("savepoints", list_savepoints=list_savepoints_seam)
    assert result.exit_code == 0
    assert "deadbeef" in result.output
    assert "ref-only" in result.output or "turn" in result.output


def test_unwind_success(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_run(tmp_path, monkeypatch)
    point = SavePointRef(
        n=1,
        sha="abc123",
        label="x",
        ref="refs/codexloop/r/1",
        at=datetime(2026, 1, 1, tzinfo=UTC),
        plan_item=None,
        committed=True,
    )

    def unwind_savepoint_seam(*a, **k) -> object:
        return UnwindResult(to=point, backup_ref="refs/backup", restored_sha="abc123")

    result = _invoke("unwind", "1", unwind_savepoint=unwind_savepoint_seam)
    assert result.exit_code == 0
    assert "restored" in result.output


def test_reset_and_snapshot_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_run(tmp_path, monkeypatch)

    class _Point:
        n = 1
        sha = "abc123456789"
        label = "reset"
        ref = "refs/codexloop/x/1"
        committed = True

    def create_savepoint_seam(**kwargs) -> object:
        return _Point()

    result = _invoke("reset", create_savepoint=create_savepoint_seam)
    assert result.exit_code == 0
    assert "savepoint 1" in result.output

    def take_snapshot_seam(**kwargs) -> object:
        return Path("/tmp/snap")

    result = _invoke(
        "snapshot",
        "named",
        take_snapshot=take_snapshot_seam,
        create_savepoint=create_savepoint_seam,
    )
    assert result.exit_code == 0
    assert "snapshot" in result.output


def test_ops_configuration_errors_exit_2() -> None:
    from vibey.domain.codexloop.models.configuration_error import ConfigurationError

    def boom(*_a: object, **_k: object) -> object:
        raise ConfigurationError("no run")

    seams = dict.fromkeys(
        (
            "enqueue_run_control",
            "list_savepoints",
            "unwind_savepoint",
            "create_savepoint",
            "take_snapshot",
        ),
        boom,
    )
    for args in (
        ("stop",),
        ("prompt", "hi", "--now"),
        ("model", "gpt-5"),
        ("effort", "high"),
        ("approval", "never"),
        ("sandbox", "workspace-write"),
        ("cwd", "/tmp"),
        ("savepoints",),
        ("unwind", "1"),
        ("reset",),
        ("snapshot", "x"),
    ):
        assert _invoke(*args, **seams).exit_code == 2, args


def test_effort_rejects_invalid_value() -> None:
    result = _invoke("effort", "ludicrous")
    assert result.exit_code == 2


def test_capacity_prints_both_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    windows = PlanWindows(
        primary=None,
        secondary=RateLimitWindow(used_percent=20.0, window_minutes=60, resets_at=None),
        plan_type=None,
        limit_reached="primary",
    )

    def read_capacity_windows_seam() -> object:
        return windows

    result = _invoke("capacity", read_capacity_windows=read_capacity_windows_seam)
    assert result.exit_code == 0
    assert "primary: unavailable" in result.output
    assert "secondary: used=20.0%" in result.output
    assert "limit_reached: primary" in result.output


def test_reset_none_exits_1(monkeypatch: pytest.MonkeyPatch) -> None:
    def create_savepoint_seam(**kwargs) -> object:
        return None

    result = _invoke("reset", create_savepoint=create_savepoint_seam)
    assert result.exit_code == 1
    assert "not a git repository" in result.output


def test_reset_ref_only(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Point:
        n = 2
        sha = "ffffffffffff"
        label = "reset"
        ref = "refs/codexloop/x/2"
        committed = False

    def create_savepoint_seam(**kwargs) -> object:
        return _Point()

    result = _invoke("reset", create_savepoint=create_savepoint_seam)
    assert result.exit_code == 0
    assert "ref-only" in result.output


def test_snapshot_restore_and_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def restore_run_snapshot_seam(name, run_id=None) -> object:
        return seen.append(name)

    result = _invoke(
        "snapshot", "--restore", "snap-a", restore_run_snapshot=restore_run_snapshot_seam
    )
    assert result.exit_code == 0
    assert seen == ["snap-a"]
    assert "restored snapshot snap-a" in result.output

    def take_snapshot_seam(**kwargs) -> object:
        return (_ for _ in ()).throw(FileNotFoundError("missing"))

    result = _invoke(
        "snapshot", take_snapshot=take_snapshot_seam, restore_run_snapshot=restore_run_snapshot_seam
    )
    assert result.exit_code == 2


def test_unwind_without_backup_ref(monkeypatch: pytest.MonkeyPatch) -> None:
    point = SavePointRef(
        n=1,
        sha="abc123",
        label="x",
        ref="refs/codexloop/r/1",
        at=datetime(2026, 1, 1, tzinfo=UTC),
    )

    def unwind_savepoint_seam(*a, **k) -> object:
        return UnwindResult(to=point, backup_ref=None, restored_sha="abc123")

    result = _invoke("unwind", "1", "--no-backup", unwind_savepoint=unwind_savepoint_seam)
    assert result.exit_code == 0
    assert "backup" not in result.output
