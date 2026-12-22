# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam a test uses to hand the CLI another composition (#415)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
import typer
from typer.testing import CliRunner

from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.cli_composition_interface import (
    CliCompositionInterface,
)


class _Opened(Exception):
    """Raised in place of opening the app, so no database is needed."""


class _Spy:
    def __init__(self) -> None:
        self.opened = 0

    @asynccontextmanager
    async def open_app(self) -> AsyncIterator[None]:
        self.opened += 1
        raise _Opened
        yield  # pragma: no cover - makes this a generator


def _probe() -> tuple[typer.Typer, list[CliComposition]]:
    app = typer.Typer()
    seen: list[CliComposition] = []

    @app.callback()
    def root(ctx: typer.Context) -> None:
        CliComposition.bind(ctx)

    @app.command()
    def go() -> None:
        seen.append(CliComposition.current())

    return app, seen


def test_current_defaults_outside_a_context() -> None:
    first = CliComposition.current()

    assert isinstance(first, CliComposition)
    assert CliComposition.current() is not first


def test_current_finds_the_object_the_runner_passed() -> None:
    app, seen = _probe()
    mine = CliComposition(open_app=_Spy().open_app)

    result = CliRunner().invoke(app, ["go"], obj=mine)

    assert result.exit_code == 0, result.output
    assert seen == [mine]
    # The binding ends with the invocation: the next one must not inherit it.
    assert CliComposition.current() is not mine


def test_an_invocation_with_no_object_binds_nothing() -> None:
    app, seen = _probe()

    CliRunner().invoke(app, ["go"])

    assert len(seen) == 1 and CliComposition.current() is not seen[0]


def test_the_composition_satisfies_its_interface() -> None:
    assert isinstance(CliComposition(), CliCompositionInterface)


@pytest.mark.parametrize(
    "argv",
    [["gates"], ["visual", "waive", "00000000-0000-0000-0000-000000000000"]],
    ids=["command-class", "main-module"],
)
def test_the_real_app_opens_the_composition_it_was_given(argv: list[str]) -> None:
    spy = _Spy()

    result = CliRunner().invoke(Main.app, argv, obj=CliComposition(open_app=spy.open_app))

    assert spy.opened == 1, result.output
