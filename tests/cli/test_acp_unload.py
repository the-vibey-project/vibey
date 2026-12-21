# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey acp unload`: stop the services `vibey acp` loaded for good (ADR-0101, review M4).

`launchctl bootout` alone lasts until the next login; the plist goes too, but only one that is
still exactly what vibey wrote. Real unit files and a real record, a recording service manager.
Module-level test functions (ADR-0016)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from vibey.application.engine.contracts.unit_outcome import UnitOutcome
from vibey.bootstrap.engine.models.acp_machine import AcpMachine
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.acp_unload_command import AcpUnloadCommand
from vibey.cli.engine.services.interfaces.acp_unload_command_interface import (
    AcpUnloadCommandInterface,
)
from vibey.domain.engine.services.acp_settings import AcpSettings
from vibey.domain.engine.services.supervisor_planner import SupervisorPlanner
from vibey.infrastructure.engine.services.acp_service_units import AcpServiceUnits
from vibey.infrastructure.engine.services.supervisor_host import SupervisorHost
from vibey.infrastructure.engine.services.supervisor_installer import SupervisorInstaller
from vibey.infrastructure.engine.services.supervisor_settings_loader import SupervisorSettingsLoader
from vibey.infrastructure.engine.services.timer_unit_renderer import TimerUnitRenderer

runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


class Manager:
    def __init__(self, *, loaded: set[str] | None = None) -> None:
        self.loaded = set(loaded or ())
        self.calls: list[tuple[str, str]] = []
        self.fail: set[str] = set()
        self.refusal = ""
        self.reload_fails = False

    def refused(self) -> str:
        return self.refusal

    def unload(self, label: str) -> UnitOutcome:
        self.calls.append(("unload", label))
        if label in self.fail:
            return UnitOutcome(label, "", "failed", "bootout exited 5")
        if label in self.loaded:
            self.loaded.discard(label)
            return UnitOutcome(label, "", "unloaded")
        return UnitOutcome(label, "", "not-loaded")

    def forget_unit_files(self) -> UnitOutcome:
        self.calls.append(("forget", ""))
        return UnitOutcome("", "", "failed" if self.reload_fails else "unchanged", "no bus")

    def unload_commands(self, labels: Iterable[str]) -> tuple[str, ...]:
        return ()


def _no_manager(argv: Sequence[str]) -> tuple[int, str]:
    raise AssertionError(argv)


def _units(tmp_path: Path) -> AcpServiceUnits:
    host = SupervisorHost(
        "launchd",
        home=tmp_path / "home",
        environ={},
        uid=501,
        run=_no_manager,
        temp_roots=lambda: (Path("/volatile"),),
    )
    config = tmp_path / "cfg" / "vibey.toml"
    config.parent.mkdir(exist_ok=True)
    return AcpServiceUnits(
        host,
        SupervisorInstaller(
            host,
            SupervisorPlanner(),
            TimerUnitRenderer(),
            which=lambda n: None,
            python="/opt/vibey/bin/vibey",
        ),
        SupervisorPlanner(),
        SupervisorSettingsLoader(),
        config_path=config,
        workdir="",
        state_dir=tmp_path / "hub",
        launcher="/opt/vibey/bin/vibey",
        roots=(tmp_path,),
    )


def _command(
    tmp_path: Path, manager: Manager, units: AcpServiceUnits | None, said: list[str]
) -> AcpUnloadCommand:
    def machine(settings: AcpSettings, *, user_config: Path) -> AcpMachine:
        assert user_config == tmp_path / "cfg" / "vibey.toml"
        return AcpMachine(
            connector=None,  # type: ignore[arg-type]
            postgres=None,  # type: ignore[arg-type]
            lock=None,  # type: ignore[arg-type]
            units=units,
            loader=manager if units is not None else None,  # type: ignore[arg-type]
        )

    return AcpUnloadCommand(
        machine=machine, user_config=lambda: tmp_path / "cfg" / "vibey.toml", echo=said.append
    )


def test_the_command_is_its_interface(tmp_path: Path) -> None:
    assert isinstance(_command(tmp_path, Manager(), None, []), AcpUnloadCommandInterface)


def test_unload_stops_each_unit_and_removes_only_what_vibey_wrote(tmp_path: Path) -> None:
    units = _units(tmp_path)
    hub, worker = units.write(("hub", "worker"), "always")
    Path(worker.path).write_text("edited by you")
    manager, said = Manager(loaded={"dev.vibey.hub", "dev.vibey.worker"}), []

    assert _command(tmp_path, manager, units, said).run() == 0

    assert manager.calls == [
        ("unload", "dev.vibey.hub"),
        ("unload", "dev.vibey.worker"),
        ("forget", ""),
    ]
    assert not Path(hub.path).exists()
    assert Path(worker.path).read_text() == "edited by you"  # the operator's edit stays
    assert "dev.vibey.hub: unloaded; unit file removed" in said
    assert any("dev.vibey.worker: unloaded;" in s and "is kept" in s for s in said)
    assert "auto_services = false" in said[-1]


def test_unload_is_idempotent(tmp_path: Path) -> None:
    units = _units(tmp_path)
    units.write(("hub",), "always")
    said: list[str] = []
    assert _command(tmp_path, Manager(loaded={"dev.vibey.hub"}), units, said).run() == 0
    again: list[str] = []
    assert _command(tmp_path, Manager(), units, again).run() == 0
    assert again == ["vibey acp loaded no service here; nothing to unload"]


def test_a_unit_that_would_not_unload_keeps_its_file_and_fails(tmp_path: Path) -> None:
    units = _units(tmp_path)
    (hub,) = units.write(("hub",), "always")
    manager = Manager(loaded={"dev.vibey.hub"})
    manager.fail = {"dev.vibey.hub"}
    said: list[str] = []
    assert _command(tmp_path, manager, units, said).run() == 1
    assert Path(hub.path).exists()
    assert "not unloaded" in said[0]


def test_a_file_that_cannot_be_removed_or_a_manager_that_will_not_reload_fails(
    tmp_path: Path,
) -> None:
    units = _units(tmp_path)
    units.write(("hub",), "always")
    agents = tmp_path / "home" / "Library" / "LaunchAgents"
    agents.chmod(0o500)
    manager, said = Manager(loaded={"dev.vibey.hub"}), []
    manager.reload_fails = True
    try:
        assert _command(tmp_path, manager, units, said).run() == 1
    finally:
        agents.chmod(0o700)
    assert any("dev.vibey.hub: unloaded;" in s for s in said)
    assert any("did not reload" in s for s in said)


def test_root_is_refused_and_no_machine_means_nothing(tmp_path: Path) -> None:
    manager, said = Manager(), []
    manager.refusal = "vibey acp is running as root"
    assert _command(tmp_path, manager, _units(tmp_path), said).run() == 1
    assert "root" in said[0]
    nothing: list[str] = []
    assert _command(tmp_path, Manager(), None, nothing).run() == 0
    assert "nothing to unload" in nothing[0]


def test_vibey_acp_unload_reaches_the_command(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    class _Recorder:
        def run(self) -> int:
            calls.append("unload")
            return 0

    monkeypatch.setattr(
        "vibey.cli.engine.services.acp_unload_command.AcpUnloadCommand.acp_unload",
        Mock(return_value=_Recorder()),
    )
    result = runner.invoke(Main.app, ["acp", "unload"])
    assert result.exit_code == 0 and calls == ["unload"]


def test_an_unknown_action_is_a_usage_error() -> None:
    result = runner.invoke(Main.app, ["acp", "reload"])
    assert result.exit_code == 2
    assert "unload" in result.output


def test_the_real_command_reads_the_users_own_file() -> None:
    from vibey.cli.engine.services.acp_unload_command import AcpUnloadCommand

    # The hermetic fixture replaces `BootstrapSupport.acp_user_config`; the command was built
    # with the real one, so compare by identity of the function it holds.
    user_config = AcpUnloadCommand.acp_unload()._user_config  # type: ignore[attr-defined]
    assert user_config.__qualname__ == "BootstrapSupport.acp_user_config"


def test_on_systemd_a_unit_file_deleted_by_hand_unloads_cleanly_and_clears_the_record(
    tmp_path: Path,
) -> None:
    from vibey.infrastructure.engine.services.service_loader import ServiceLoader

    calls: list[tuple[str, ...]] = []

    def manager(argv: Sequence[str]) -> tuple[int, str]:
        calls.append(tuple(argv))
        if "is-active" in argv:
            return 3, "inactive"
        return (1, "Unit file does not exist") if "disable" in argv else (0, "")

    host = SupervisorHost(
        "systemd",
        home=tmp_path / "home",
        environ={},
        uid=501,
        run=manager,
        temp_roots=lambda: (Path("/volatile"),),
    )
    config = tmp_path / "cfg" / "vibey.toml"
    config.parent.mkdir()
    units = AcpServiceUnits(
        host,
        SupervisorInstaller(
            host,
            SupervisorPlanner(),
            TimerUnitRenderer(),
            which=lambda n: None,
            python="/opt/vibey/bin/vibey",
        ),
        SupervisorPlanner(),
        SupervisorSettingsLoader(),
        config_path=config,
        workdir="",
        state_dir=tmp_path / "hub",
        launcher="/opt/vibey/bin/vibey",
        roots=(tmp_path,),
    )
    (hub,) = units.write(("hub",), "always")
    Path(hub.path).unlink()  # deleted by hand
    loader = ServiceLoader(host, manager, 501, euid=501)

    def machine(settings: AcpSettings, *, user_config: Path) -> AcpMachine:
        return AcpMachine(
            connector=None,  # type: ignore[arg-type]
            postgres=None,  # type: ignore[arg-type]
            lock=None,  # type: ignore[arg-type]
            units=units,
            loader=loader,
        )

    command = AcpUnloadCommand(machine=machine, user_config=lambda: config, echo=lambda s: None)
    assert command.run() == 0
    assert units.recorded() == ()
    assert not any("disable" in call for call in calls)
    assert command.run() == 0  # and again


class Searxng:
    def __init__(self, why: str = "") -> None:
        self.why = why
        self.removed = 0
        self.disabled = False

    def remove_container(self) -> str:
        self.removed += 1
        return self.why

    def disable(self) -> None:
        self.disabled = True


def _searxng_command(
    tmp_path: Path, manager: Manager, units: AcpServiceUnits, said: list[str], searxng: Searxng
) -> AcpUnloadCommand:
    def machine(settings: AcpSettings, *, user_config: Path) -> AcpMachine:
        return AcpMachine(
            connector=None,  # type: ignore[arg-type]
            postgres=None,  # type: ignore[arg-type]
            lock=None,  # type: ignore[arg-type]
            units=units,
            loader=manager,  # type: ignore[arg-type]
            searxng=searxng,  # type: ignore[arg-type]
        )

    return AcpUnloadCommand(
        machine=machine, user_config=lambda: tmp_path / "cfg" / "vibey.toml", echo=said.append
    )


def test_unload_removes_the_searxng_container_and_keeps_its_files(tmp_path: Path) -> None:
    units = _units(tmp_path)
    (unit,) = units.write(("searxng",), "always")
    manager, said, searxng = Manager(loaded={"dev.vibey.searxng"}), [], Searxng()

    assert _searxng_command(tmp_path, manager, units, said, searxng).run() == 0

    assert manager.calls[0] == ("unload", "dev.vibey.searxng")
    assert searxng.removed == 1 and not Path(unit.path).exists()
    assert any("SearXNG container is removed" in s and "kept" in s for s in said)
    assert searxng.disabled  # stopped for good: no session loads it again
    assert any("stopped for good" in s and "vibey searxng install" in s for s in said)


def test_a_container_that_will_not_go_fails_the_unload(tmp_path: Path) -> None:
    units = _units(tmp_path)
    units.write(("searxng",), "always")
    said: list[str] = []
    command = _searxng_command(tmp_path, Manager(), units, said, Searxng("daemon down"))
    assert command.run() == 1
    assert any("daemon down" in s for s in said)


def test_no_searxng_unit_removes_no_container(tmp_path: Path) -> None:
    units = _units(tmp_path)
    units.write(("hub",), "always")
    searxng = Searxng()
    assert _searxng_command(tmp_path, Manager(), units, [], searxng).run() == 0
    assert searxng.removed == 0


def test_an_unreadable_supervisor_table_names_no_searxng_label(tmp_path: Path) -> None:
    units = _units(tmp_path)
    units.write(("hub",), "always")
    (tmp_path / "cfg" / "vibey.toml").write_text("[supervisor]\nlabel_prefix = 3\n", "utf-8")
    searxng = Searxng()
    _searxng_command(tmp_path, Manager(), units, [], searxng).run()
    assert searxng.removed == 0


def test_unload_says_when_it_cannot_mark_the_stop_and_goes_on(tmp_path: Path) -> None:
    units = _units(tmp_path)
    units.write(("searxng",), "always")
    said: list[str] = []
    searxng = Searxng()

    def broken() -> None:
        raise ValueError("the folder is not yours")

    searxng.disable = broken  # type: ignore[method-assign]
    manager = Manager()
    assert _searxng_command(tmp_path, manager, units, said, searxng).run() == 1
    assert searxng.removed == 1 and ("forget", "") in manager.calls
    assert any("could not be marked stopped for good" in s for s in said)
