# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey up`'s loop-service step (vibey#1029): only in service mode, and only "started" once
the service is seen consuming."""

from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest
import typer

from vibey.cli.engine.services.loop_up_step import LoopUpStep
from vibey.domain.engine.models.loop import Loop
from vibey.infrastructure.engine.models.engine_invocation_settings import EngineInvocationSettings

SERVICE = {
    "VIBEY_ENGINE_INVOCATION": "service",
    "VIBEY_BUS_AMQP_URL": "amqp://u:p@broker:5672/",
}


class FakeReadiness:
    """Each loop answers its reasons in turn; the last one repeats."""

    def __init__(self, **reasons: list[str | None]) -> None:
        self._reasons = reasons
        self.asked: list[tuple[Loop, dict[str, str], str]] = []

    async def unready_reason(
        self, loop_id: Loop, seats: Mapping[str, str], model: str
    ) -> str | None:
        self.asked.append((loop_id, dict(seats), model))
        left = self._reasons.get(loop_id.value, [None])
        return left.pop(0) if len(left) > 1 else left[0]


class FakeBus:
    def __init__(self, readiness: FakeReadiness, *, broken: str | None = None) -> None:
        self._readiness = readiness
        self._broken = broken
        self.closed = 0

    async def readiness(self) -> FakeReadiness:
        if self._broken is not None:
            raise OSError(self._broken)
        return self._readiness

    async def aclose(self) -> None:
        self.closed += 1


class FakeLauncher:
    def __init__(self) -> None:
        self.started: list[tuple[tuple[str, ...], Path]] = []

    def start(self, args: Sequence[str], *, log: Path) -> int:
        self.started.append((tuple(args), log))
        return 42


class Rig:
    def __init__(
        self,
        tmp_path: Path,
        *,
        environ: Mapping[str, str] = SERVICE,
        config: str = "",
        readiness: FakeReadiness | None = None,
        broken: str | None = None,
    ) -> None:
        path = tmp_path / "vibey.toml"
        if config:
            path.write_text(config)
        self.readiness = readiness or FakeReadiness()
        self.bus = FakeBus(self.readiness, broken=broken)
        self.launcher = FakeLauncher()
        self.opened: list[EngineInvocationSettings] = []

        def bus(settings: EngineInvocationSettings) -> FakeBus:
            self.opened.append(settings)
            return self.bus

        self.step = LoopUpStep(
            launcher=self.launcher,
            log_dir=lambda: Path("/logs"),
            config_path=lambda: path,
            environ=lambda: environ,
            bus=bus,  # type: ignore[arg-type]
        )


def test_subprocess_mode_says_and_does_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rig = Rig(tmp_path, environ={})

    rig.step.run(timeout=1.0, enabled=True, dry_run=False)

    assert rig.opened == [] and rig.launcher.started == []
    assert capsys.readouterr().out == ""


def test_an_unserved_loop_is_started_and_waited_for(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    readiness = FakeReadiness(paidloop=["no router", "no seat", None])
    rig = Rig(tmp_path, readiness=readiness)

    rig.step.run(timeout=30.0, enabled=True, dry_run=False)

    assert rig.launcher.started == [
        (("loop-service", "--loop", "paidloop"), Path("/logs/loop-paidloop.log"))
    ]
    assert "paidloop started (pid 42)" in capsys.readouterr().out
    assert readiness.asked[0] == (Loop.PAIDLOOP, {"claudeloop": "claudeloop"}, "claudeloop")
    assert rig.bus.closed == 1


def test_a_served_loop_is_left_alone(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rig = Rig(tmp_path, environ={**SERVICE, "VIBEY_FEATURE_GPTOSSLOOP": "1"})

    rig.step.run(timeout=1.0, enabled=True, dry_run=False)

    assert rig.launcher.started == []
    out = capsys.readouterr().out
    assert "sovereignloop: already served" in out and "paidloop: already served" in out
    seats = rig.readiness.asked[0][1]
    assert rig.readiness.asked[0][0] is Loop.SOVEREIGNLOOP and len(seats) == 1


def test_a_loop_that_never_serves_is_a_failure_naming_its_log(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rig = Rig(tmp_path, readiness=FakeReadiness(paidloop=["no paidloop router is consuming"]))

    with pytest.raises(typer.Exit) as exit_info:
        rig.step.run(timeout=0.0, enabled=True, dry_run=False)

    assert exit_info.value.exit_code == 1
    err = capsys.readouterr().err
    assert "not serving after 0s" in err and "loop-paidloop.log" in err
    assert rig.bus.closed == 1


def test_dry_run_only_reads(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rig = Rig(tmp_path, readiness=FakeReadiness(paidloop=["no router"]))

    rig.step.run(timeout=1.0, enabled=True, dry_run=True)

    assert rig.launcher.started == []
    assert "would start: vibey loop-service --loop paidloop" in capsys.readouterr().out


def test_an_unreachable_broker_is_a_failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rig = Rig(tmp_path, broken="connection refused")

    with pytest.raises(typer.Exit):
        rig.step.run(timeout=1.0, enabled=True, dry_run=False)

    assert "connection refused" in capsys.readouterr().err
    assert rig.launcher.started == [] and rig.bus.closed == 1


def test_an_unreachable_broker_is_only_said_on_a_dry_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rig = Rig(tmp_path, broken="connection refused")

    rig.step.run(timeout=1.0, enabled=True, dry_run=True)

    assert "not reachable (connection refused)" in capsys.readouterr().out


@pytest.mark.parametrize("dry_run", [False, True])
def test_service_mode_without_a_broker_url(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], dry_run: bool
) -> None:
    rig = Rig(tmp_path, environ={"VIBEY_ENGINE_INVOCATION": "service"})

    if dry_run:
        rig.step.run(timeout=1.0, enabled=True, dry_run=True)
    else:
        with pytest.raises(typer.Exit):
            rig.step.run(timeout=1.0, enabled=True, dry_run=False)

    said = capsys.readouterr()
    assert "no AMQP URL" in said.out + said.err
    assert rig.opened == []


def test_no_loops_skips_and_says_so(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rig = Rig(tmp_path)

    rig.step.run(timeout=1.0, enabled=False, dry_run=False)

    assert rig.opened == []
    assert "skipped (--no-loops)" in capsys.readouterr().out


def test_an_enabled_engine_with_no_seat_and_a_broken_config_are_said(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rig = Rig(
        tmp_path, config='[project]\nname = "p"\n[engines]\nenabled = ["claudeloop", "codexloop"]\n'
    )
    rig.step.run(timeout=1.0, enabled=True, dry_run=False)
    assert "codexloop is enabled but is no paidloop seat" in capsys.readouterr().err

    broken = Rig(tmp_path, config="[engines\n")
    broken.step.run(timeout=1.0, enabled=True, dry_run=False)
    assert "vibey.toml was not read" in capsys.readouterr().err
