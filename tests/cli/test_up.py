# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey up`: database reachable, the hub running, one all-projects worker running."""

from collections.abc import Sequence
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

from vibey.bootstrap.engine.models.database_not_configured import DatabaseNotConfigured
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.up_command import UpCommand
from vibey.infrastructure.engine.models.postgres_install_result import PostgresInstallResult
from vibey.infrastructure.engine.models.postgres_status import PostgresStatus
from vibey.infrastructure.engine.models.process_info import ProcessInfo
from vibey.infrastructure.engine.models.stop_plan import StopPlan

LOG = Path("/state/vibey/worker.log")


class FakeProbe:
    def __init__(self, *failures: str | None) -> None:
        self._results = list(failures) or [None]
        self.checked: list[str] = []

    def check(self, dsn: str, *, timeout: float) -> str | None:
        self.checked.append(dsn)
        return self._results.pop(0) if len(self._results) > 1 else self._results[0]


class FakePostgres:
    def __init__(self, *, ok: bool = True) -> None:
        self.ok = ok
        self.installed = 0

    def install(self) -> PostgresInstallResult:
        self.installed += 1
        status = PostgresStatus(True, self.ok, True, None, "x")
        return PostgresInstallResult(ok=self.ok, changed=True, detail="why not", status=status)


class FakeHub:
    def __init__(self) -> None:
        self.started: list[float] = []

    def start(self, timeout: float) -> None:
        self.started.append(timeout)
        typer.echo("hub started: http://127.0.0.1:8765/api/v1 (pid 5)")


class FakeStopper:
    def __init__(self, *argvs: tuple[str, ...]) -> None:
        self._workers = tuple(
            ProcessInfo(pid=100 + i, ppid=1, uid=501, state="S", argv=argv)
            for i, argv in enumerate(argvs)
        )

    def plan(self, project_id: str | None = None, *, include_shared: bool = False) -> StopPlan:
        assert include_shared  # `up` must see shared workers to avoid starting a second
        return StopPlan(self._workers, ())


class FakeLauncher:
    def __init__(self) -> None:
        self.started: list[tuple[Sequence[str], Path]] = []

    def start(self, args: Sequence[str], *, log: Path) -> int:
        self.started.append((tuple(args), log))
        return 777


class FakeLoopStep:
    def __init__(self, hub: FakeHub) -> None:
        self.calls: list[tuple[float, bool, bool, int]] = []
        self._hub = hub

    def run(self, *, timeout: float, enabled: bool, dry_run: bool) -> None:
        self.calls.append((timeout, enabled, dry_run, len(self._hub.started)))


def _up(
    *,
    loop_steps: list[FakeLoopStep] | None = None,
    probe: FakeProbe | None = None,
    postgres: FakePostgres | None = None,
    stopper: FakeStopper | None = None,
    dsn: str | None = "postgresql://u@h/db",
) -> tuple[UpCommand, FakeProbe, FakePostgres, FakeHub, FakeLauncher]:
    probe = probe or FakeProbe()
    postgres = postgres or FakePostgres()
    hub, launcher = FakeHub(), FakeLauncher()

    loop_step = FakeLoopStep(hub)
    if loop_steps is not None:
        loop_steps.append(loop_step)

    def database_url() -> str:
        if dsn is None:
            raise DatabaseNotConfigured
        return dsn

    command = UpCommand(
        database_url=database_url,
        probe=probe,
        postgres=postgres,
        hub=hub,
        stopper=stopper or FakeStopper(),
        launcher=launcher,
        default_log=lambda: LOG,
        loop_step=loop_step,
    )
    return command, probe, postgres, hub, launcher


def test_everything_down_starts_the_hub_and_one_shared_worker(
    capsys: pytest.CaptureFixture[str],
) -> None:
    command, probe, postgres, hub, launcher = _up()

    command.run(
        timeout=5.0,
        install_postgres=False,
        hub=True,
        worker=True,
        loops=True,
        worker_args=("--x",),
        log=None,
        dry_run=False,
    )

    assert probe.checked == ["postgresql://u@h/db"]
    assert postgres.installed == 0
    assert hub.started == [5.0]
    assert launcher.started == [(("worker", "--all-projects", "--x"), LOG)]
    out = capsys.readouterr().out
    assert "database: reachable" in out
    assert "worker started (pid 777)" in out
    assert "vibey doctor" in out


def test_a_running_shared_worker_is_left_alone(capsys: pytest.CaptureFixture[str]) -> None:
    stopper = FakeStopper(("/bin/vibey", "worker", "--all-projects"))
    command, _, _, _, launcher = _up(stopper=stopper)

    command.run(
        timeout=5.0,
        install_postgres=False,
        hub=True,
        worker=True,
        loops=True,
        worker_args=(),
        log=None,
        dry_run=False,
    )

    assert launcher.started == []
    assert "worker already running (pid 100)" in capsys.readouterr().out


def test_a_project_scoped_worker_does_not_count_as_the_shared_one() -> None:
    stopper = FakeStopper(("/bin/vibey", "worker", "--project", "abc"))
    command, _, _, _, launcher = _up(stopper=stopper)

    command.run(
        timeout=5.0,
        install_postgres=False,
        hub=True,
        worker=True,
        loops=True,
        worker_args=(),
        log=Path("/mine.log"),
        dry_run=False,
    )

    assert launcher.started == [(("worker", "--all-projects"), Path("/mine.log"))]


def test_no_hub_and_no_worker_start_neither(capsys: pytest.CaptureFixture[str]) -> None:
    command, _, _, hub, launcher = _up()

    command.run(
        timeout=5.0,
        install_postgres=False,
        hub=False,
        worker=False,
        loops=True,
        worker_args=(),
        log=None,
        dry_run=False,
    )

    assert hub.started == [] and launcher.started == []
    out = capsys.readouterr().out
    assert "hub: skipped" in out and "worker: skipped" in out


def test_an_unset_dsn_is_a_refusal_never_a_guess() -> None:
    command, probe, _, hub, launcher = _up(dsn=None)

    with pytest.raises(DatabaseNotConfigured):
        command.run(
            timeout=5.0,
            install_postgres=False,
            hub=True,
            worker=True,
            loops=True,
            worker_args=(),
            log=None,
            dry_run=False,
        )

    assert probe.checked == [] and hub.started == [] and launcher.started == []


def test_an_unreachable_database_stops_before_anything_starts(
    capsys: pytest.CaptureFixture[str],
) -> None:
    command, _, postgres, hub, launcher = _up(probe=FakeProbe("connection refused"))

    with pytest.raises(typer.Exit) as exit_info:
        command.run(
            timeout=5.0,
            install_postgres=False,
            hub=True,
            worker=True,
            loops=True,
            worker_args=(),
            log=None,
            dry_run=False,
        )

    assert exit_info.value.exit_code == 1
    assert postgres.installed == 0 and hub.started == [] and launcher.started == []
    err = capsys.readouterr().err
    assert "connection refused" in err and "--install-postgres" in err


def test_install_postgres_installs_then_rechecks(capsys: pytest.CaptureFixture[str]) -> None:
    command, probe, postgres, hub, _ = _up(probe=FakeProbe("refused", None))

    command.run(
        timeout=5.0,
        install_postgres=True,
        hub=True,
        worker=False,
        loops=True,
        worker_args=(),
        log=None,
        dry_run=False,
    )

    assert postgres.installed == 1 and len(probe.checked) == 2 and hub.started == [5.0]
    assert "database: reachable" in capsys.readouterr().out


def test_a_failed_install_is_reported(capsys: pytest.CaptureFixture[str]) -> None:
    command, _, _, hub, _ = _up(probe=FakeProbe("refused"), postgres=FakePostgres(ok=False))

    with pytest.raises(typer.Exit) as exit_info:
        command.run(
            timeout=5.0,
            install_postgres=True,
            hub=True,
            worker=True,
            loops=True,
            worker_args=(),
            log=None,
            dry_run=False,
        )

    assert exit_info.value.exit_code == 1 and hub.started == []
    assert "why not" in capsys.readouterr().err


def test_install_succeeding_but_the_database_still_down_is_a_failure(
    capsys: pytest.CaptureFixture[str],
) -> None:
    command, _, postgres, hub, _ = _up(probe=FakeProbe("refused", "still refused"))

    with pytest.raises(typer.Exit):
        command.run(
            timeout=5.0,
            install_postgres=True,
            hub=True,
            worker=True,
            loops=True,
            worker_args=(),
            log=None,
            dry_run=False,
        )

    assert postgres.installed == 1 and hub.started == []
    assert "still refused" in capsys.readouterr().err


def test_dry_run_changes_nothing_and_says_so(capsys: pytest.CaptureFixture[str]) -> None:
    command, probe, postgres, hub, launcher = _up()

    command.run(
        timeout=5.0,
        install_postgres=True,
        hub=True,
        worker=True,
        loops=True,
        worker_args=("--y",),
        log=None,
        dry_run=True,
    )

    assert probe.checked == ["postgresql://u@h/db"]  # reading is allowed
    assert postgres.installed == 0 and hub.started == [] and launcher.started == []
    out = capsys.readouterr().out
    assert "would start the hub" in out
    assert "would start: vibey worker --all-projects --y" in out


def test_dry_run_with_an_unreachable_database_is_not_a_failure(
    capsys: pytest.CaptureFixture[str],
) -> None:
    command, _, postgres, _, _ = _up(probe=FakeProbe("refused"))

    command.run(
        timeout=5.0,
        install_postgres=True,
        hub=False,
        worker=False,
        loops=True,
        worker_args=(),
        log=None,
        dry_run=True,
    )

    assert postgres.installed == 0
    assert "would install PostgreSQL" in capsys.readouterr().out


def test_dry_run_with_an_unreachable_database_and_no_install_says_what_to_do(
    capsys: pytest.CaptureFixture[str],
) -> None:
    command, _, _, _, _ = _up(probe=FakeProbe("refused"))

    command.run(
        timeout=5.0,
        install_postgres=False,
        hub=False,
        worker=False,
        loops=True,
        worker_args=(),
        log=None,
        dry_run=True,
    )

    assert "database: not reachable (refused)" in capsys.readouterr().out


def test_dry_run_with_a_running_worker_starts_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    command, _, _, _, launcher = _up(stopper=FakeStopper(("vibey", "worker", "--all-projects")))

    command.run(
        timeout=5.0,
        install_postgres=False,
        hub=False,
        worker=True,
        loops=True,
        worker_args=(),
        log=None,
        dry_run=True,
    )

    assert launcher.started == []
    assert "worker already running" in capsys.readouterr().out


def test_the_cli_wires_up_to_the_command(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, object]] = []

    class Recorder:
        def run(self, **kwargs: object) -> None:
            calls.append(kwargs)

    monkeypatch.setattr(Main, "UP", Recorder())

    result = CliRunner().invoke(
        Main.app,
        [
            "up",
            "--timeout",
            "3",
            "--install-postgres",
            "--no-hub",
            "--no-worker",
            "--no-loops",
            "--dry-run",
            "--log",
            "/l.log",
            "--",
            "--engines",
            "claudeloop",
        ],
    )

    assert result.exit_code == 0, result.output
    assert calls == [
        {
            "timeout": 3.0,
            "install_postgres": True,
            "hub": False,
            "worker": False,
            "loops": False,
            "worker_args": ("--engines", "claudeloop"),
            "log": Path("/l.log"),
            "dry_run": True,
        }
    ]


def test_the_cli_renders_an_unset_dsn_as_a_message(monkeypatch: pytest.MonkeyPatch) -> None:
    class Refuses:
        def run(self, **kwargs: object) -> None:
            raise DatabaseNotConfigured

    monkeypatch.setattr(Main, "UP", Refuses())

    result = CliRunner().invoke(Main.app, ["up"])

    assert result.exit_code != 0
    assert "VIBEY_PG_URL" in result.output


def test_the_loop_step_runs_before_the_hub_and_hears_the_flag() -> None:
    steps: list[FakeLoopStep] = []
    command, _, _, hub, _ = _up(loop_steps=steps)

    command.run(
        timeout=7.0,
        install_postgres=False,
        hub=True,
        worker=True,
        loops=False,
        worker_args=(),
        log=None,
        dry_run=False,
    )

    # (timeout, enabled, dry_run, hubs started when it ran)
    assert steps[0].calls == [(7.0, False, False, 0)]
    assert hub.started == [7.0]
