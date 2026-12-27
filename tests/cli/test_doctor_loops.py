# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey doctor`'s `loop-bus` section (vibey#892), substituted at its declared seams."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from typer.testing import CliRunner

from tests.fakes.cli import ScriptedPreflights
from tests.fakes.local_stack import FakeLocalStackFactory
from tests.fakes.loops import UnreachableAmqpClient
from vibey.bootstrap.engine.services.interfaces.loop_doctor_composition_interface import (
    LoopDoctorCompositionInterface,
)
from vibey.bootstrap.engine.services.loop_doctor_composition import LoopDoctorComposition
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.loop_bus_doctor_interface import (
    LoopBusDoctorInterface,
)
from vibey.cli.engine.services.loop_bus_doctor import LoopBusDoctor
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.models.loop_check import LoopCheck
from vibey.infrastructure.engine.services.interfaces.loop_doctor_interface import (
    LoopDoctorInterface,
)

URL = "amqp://guest:hunter2@localhost:5672/"


class _StateFolder:
    def __init__(self, root: Path) -> None:
        self._root = root

    def path(self) -> Path:
        return self._root

    def inputs(self) -> Path:
        return self._root / "inputs"


def _composition(tmp_path: Path, amqp: InMemoryAmqpClient) -> LoopDoctorComposition:
    def factory(settings: AmqpSettings) -> InMemoryAmqpClient:
        return amqp

    return LoopDoctorComposition(amqp_factory=factory, state_folder=_StateFolder(tmp_path))


def _section(
    tmp_path: Path, environ: Mapping[str, str], amqp: InMemoryAmqpClient, toml: str = ""
) -> LoopBusDoctor:
    path = tmp_path / "vibey.toml"
    if toml:
        path.write_text(toml, encoding="utf-8")
    return LoopBusDoctor(
        environ=lambda: environ,
        config_path=lambda: path,
        composition=_composition(tmp_path, amqp),
    )


def _build(
    tmp_path: Path,
    config: VibeyConfig | None,
    *,
    local_enabled: bool,
    environ: Mapping[str, str] | None = None,
) -> LoopDoctorInterface:
    doctor = _composition(tmp_path, InMemoryAmqpClient()).build(
        config, environ or {"VIBEY_BUS_AMQP_URL": URL}, local_enabled=local_enabled
    )
    assert doctor is not None
    return doctor


def _config(**tables: object) -> VibeyConfig:
    return Config.parse_config({"project": {"name": "doctor-test"}, **tables})


async def test_the_defaults_say_nothing_and_dial_nothing(tmp_path: Path) -> None:
    amqp = UnreachableAmqpClient()

    said = await _section(tmp_path, {"VIBEY_BUS_AMQP_URL": URL}, amqp).doctor_lines()

    assert said == ([], True)
    assert amqp.attempts == 0


async def test_the_queue_backend_in_vibey_toml_puts_the_bus_in_use(tmp_path: Path) -> None:
    section = _section(
        tmp_path,
        {"VIBEY_BUS_AMQP_URL": URL},
        UnreachableAmqpClient(),
        '[project]\nname = "doctor-test"\n\n[queue]\nbackend = "rabbitmq"\n',
    )

    lines, ok = await section.doctor_lines()

    assert lines == [f"FAIL {'loop-bus':<20} broker: unreachable (connection refused)"]
    assert not ok


async def test_a_broken_vibey_toml_leaves_the_environment_to_decide(tmp_path: Path) -> None:
    amqp = UnreachableAmqpClient()
    environ = {"VIBEY_QUEUE_BACKEND": "rabbitmq", "VIBEY_BUS_AMQP_URL": URL}

    lines, ok = await _section(tmp_path, environ, amqp, "not = [valid").doctor_lines()

    assert amqp.attempts == 1
    assert not ok and "broker: unreachable" in lines[0]


async def test_service_mode_over_a_live_broker_marks_each_finding(tmp_path: Path) -> None:
    environ = {"VIBEY_ENGINE_INVOCATION": "service", "VIBEY_BUS_AMQP_URL": URL}

    lines, ok = await _section(tmp_path, environ, InMemoryAmqpClient()).doctor_lines()

    assert lines[0].startswith("PASS loop-bus")
    assert lines[0].endswith("broker: ok amqp://guest:***@localhost:5672/")
    assert any(
        line.startswith("FAIL") and "vibey loop-service --loop paidloop" in line for line in lines
    )
    assert "hunter2" not in "".join(lines)
    assert not ok


async def test_no_url_names_the_remedies_for_what_uses_the_bus(tmp_path: Path) -> None:
    amqp = UnreachableAmqpClient()

    served, ok = await _section(
        tmp_path, {"VIBEY_ENGINE_INVOCATION": "service"}, amqp
    ).doctor_lines()
    queued, _ = await _section(tmp_path, {"VIBEY_QUEUE_BACKEND": "rabbitmq"}, amqp).doctor_lines()

    assert not ok and served[0].startswith("FAIL loop-bus")
    assert "  export VIBEY_BUS_AMQP_URL=amqp://USER:PASS@HOST:5672/" in served
    assert "  export VIBEY_ENGINE_INVOCATION=subprocess" in served
    assert "  export VIBEY_QUEUE_BACKEND=postgres" not in served
    assert "  export VIBEY_QUEUE_BACKEND=postgres" in queued
    assert "  export VIBEY_ENGINE_INVOCATION=subprocess" not in queued
    assert amqp.attempts == 0


async def test_a_failure_to_check_is_a_finding_not_a_crash(tmp_path: Path) -> None:
    section = _section(
        tmp_path, {"VIBEY_ENGINE_INVOCATION": "carrier-pigeon"}, InMemoryAmqpClient()
    )

    lines, ok = await section.doctor_lines()

    assert not ok
    assert lines[0].startswith("FAIL loop-bus") and "could not check:" in lines[0]


def test_composing_dials_nothing_and_checks_the_paid_seats(tmp_path: Path) -> None:
    amqp = UnreachableAmqpClient()

    doctor = _composition(tmp_path, amqp).build(
        None, {"VIBEY_BUS_AMQP_URL": URL}, local_enabled=False
    )

    assert doctor is not None and amqp.attempts == 0
    assert doctor.loops == (LoopCheck(Loop.PAIDLOOP, ("claudeloop",), residency=False),)
    assert doctor.probe_cwd == str(tmp_path / "loop-probe")
    assert Path(doctor.probe_cwd).is_dir()


def test_a_local_engine_switched_on_adds_the_sovereign_check(tmp_path: Path) -> None:
    doctor = _build(tmp_path, None, local_enabled=True)

    sovereign, paid = doctor.loops
    assert sovereign.loop_id is Loop.SOVEREIGNLOOP and sovereign.residency
    assert len(sovereign.seats) == 1
    assert paid.loop_id is Loop.PAIDLOOP


def test_with_no_paid_engine_only_sovereignloop_is_checked(tmp_path: Path) -> None:
    config = _config(features={"gptossloop": True}, engines={"enabled": ["gptossloop"]})

    doctor = _build(tmp_path, config, local_enabled=False)

    assert [check.loop_id for check in doctor.loops] == [Loop.SOVEREIGNLOOP]


def test_a_declared_root_is_the_probes_directory(tmp_path: Path) -> None:
    config = _config(loop_services={"root": str(tmp_path / "work")})

    doctor = _build(tmp_path, config, local_enabled=False)

    assert doctor.probe_cwd == str(tmp_path / "work")


def test_no_url_composes_nothing(tmp_path: Path) -> None:
    composition = _composition(tmp_path, InMemoryAmqpClient())

    assert composition.build(None, {}, local_enabled=True) is None


def test_the_section_and_composition_satisfy_their_interfaces() -> None:
    assert isinstance(LoopBusDoctor.loop_bus_doctor(), LoopBusDoctorInterface)
    assert isinstance(LoopDoctorComposition(), LoopDoctorCompositionInterface)


class _Said:
    def __init__(self, lines: list[str], ok: bool) -> None:
        self._said = (lines, ok)

    async def doctor_lines(self) -> tuple[list[str], bool]:
        return self._said


def _doctor(section: LoopBusDoctorInterface) -> tuple[int, str]:
    composition = CliComposition(
        loop_bus=section,
        local_stack=FakeLocalStackFactory(None),
        engine_adapter=ScriptedPreflights().wrap,
    )
    result = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"}).invoke(
        Main.app, ["doctor", "--engine", "claudeloop"], obj=composition
    )
    return result.exit_code, result.output


def test_vibey_doctor_prints_the_section_and_fails_on_its_fault() -> None:
    fault = f"FAIL {'loop-bus':<20} broker: unreachable (connection refused)"

    code, output = _doctor(_Said([fault], False))

    assert code == 1
    assert "broker: unreachable (connection refused)" in output
    assert output.index("postgresql") < output.index("broker: unreachable")


def test_a_section_with_nothing_to_say_prints_nothing() -> None:
    _, output = _doctor(_Said([], True))

    assert "loop-bus" not in output
