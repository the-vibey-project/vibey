# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The codexloop commands take their collaborators from a typer-context composition (#485)."""

from __future__ import annotations

import time

import typer
from typer.testing import CliRunner

from tests.fakes.codexloop_os import FakeProcessOs
from vibey.bootstrap.codexloop.services.bootstrap import Bootstrap
from vibey.cli.codexloop.services.codexloop_composition import CodexloopComposition
from vibey.cli.codexloop.services.interfaces.codexloop_composition_interface import (
    CodexloopCompositionInterface,
)


def test_defaults_are_production() -> None:
    composition = CodexloopComposition()

    assert isinstance(composition, CodexloopCompositionInterface)
    assert composition.read_capacity_windows == Bootstrap.read_capacity_windows
    assert composition.run_doctor_checks == Bootstrap.run_doctor_checks
    assert composition.enqueue_run_control == Bootstrap.enqueue_run_control
    assert composition.sleep == time.sleep


def test_context_object_is_found() -> None:
    given = CodexloopComposition()
    app = typer.Typer()
    seen: list[CodexloopCompositionInterface] = []

    @app.command()
    def probe(ctx: typer.Context) -> None:
        seen.append(CodexloopComposition.current(ctx))

    assert CliRunner().invoke(app, [], obj=given).exit_code == 0
    assert CliRunner().invoke(app, []).exit_code == 0

    assert seen[0] is given
    assert seen[1] is not given


def test_fake_process_os_models_links_and_pids(tmp_path) -> None:  # type: ignore[no-untyped-def]
    fake = FakeProcessOs(alive={7})
    source = tmp_path / "source"
    source.write_text("7", encoding="utf-8")

    fake.link(str(source), str(tmp_path / "lock"))

    assert (tmp_path / "lock").read_text(encoding="utf-8") == "7"
    fake.kill(7, 0)
    for refused, error in ((str(tmp_path / "lock"), FileExistsError),):
        try:
            fake.link(str(source), refused)
        except error:
            continue
        raise AssertionError("an existing destination must be refused")
    try:
        fake.kill(8, 0)
    except ProcessLookupError:
        return
    raise AssertionError("an unknown pid must be dead")
