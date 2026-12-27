# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey eternity` and `vibey worker --eternity` (#1178)."""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.eternity_command import EternityCommand


def test_the_command_says_it_is_off_until_declared(tmp_path: Path) -> None:
    command = EternityCommand(root=tmp_path, environ={}, home=tmp_path)
    assert command.gate() is None
    assert command.status()[0].startswith("off:")


def test_the_command_describes_the_host_once_on(tmp_path: Path) -> None:
    command = EternityCommand(root=tmp_path, environ={"VIBEY_ETERNITY": "1"}, home=tmp_path)
    assert command.status()[0] == "enabled: one lane at a time"


def test_vibey_eternity_prints_the_status(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("VIBEY_ETERNITY", raising=False)
    result = CliRunner().invoke(Main.app, ["eternity"])
    assert result.exit_code == 0 and result.output.startswith("off:")


def test_vibey_eternity_refuses_a_bad_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "vibey.toml").write_text("[eternity]\nspeed = 1\n", encoding="utf-8")
    result = CliRunner().invoke(Main.app, ["eternity"])
    assert result.exit_code == 2
    assert "no key 'speed'" in result.output


def test_doctor_has_a_section_only_while_on(tmp_path: Path) -> None:
    assert EternityCommand(root=tmp_path, environ={}, home=tmp_path).doctor_section() is None
    on = EternityCommand(root=tmp_path, environ={"VIBEY_ETERNITY": "1"}, home=tmp_path)
    section = on.doctor_section()
    assert section is not None
    lines, ok = section()
    assert ok and lines[0] == "eternity  enabled: one lane at a time"


def test_doctor_fails_loudly_for_a_bad_table(tmp_path: Path) -> None:
    (tmp_path / "vibey.toml").write_text("[eternity]\nspeed = 1\n", encoding="utf-8")
    section = EternityCommand(root=tmp_path, environ={}, home=tmp_path).doctor_section()
    assert section is not None
    lines, ok = section()
    assert not ok and "no key 'speed'" in lines[0]
