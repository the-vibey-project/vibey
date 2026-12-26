# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re

import click
import pytest
from typer.testing import CliRunner, Result

from vibey.cli.claudeloop.controllers.app import App
from vibey.domain.engine.models.vibey_version import VibeyVersion

runner = CliRunner()

# Rich (via Typer) styles each hyphen in option names separately when color is
# on — `--session-id` becomes `\x1b[1m-\x1b[0m\x1b[1m-session\x1b[0m...` — so
# substring asserts against raw stdout flake on color-capable CI runners.
# Force a dumb, colorless terminal for every invoke in this module.
_NO_COLOR_ENV = {"NO_COLOR": "1", "TERM": "dumb", "FORCE_COLOR": "0"}
_ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;]*m")


def _invoke(*args: str) -> Result:
    return runner.invoke(App.app, list(args), env=_NO_COLOR_ENV)


def _plain(text: str) -> str:
    return _ANSI_ESCAPE.sub("", text)


def test_version_flag() -> None:
    result = _invoke("--version")
    assert result.exit_code == 0
    assert VibeyVersion.CURRENT in _plain(result.stdout)


def test_root_help_is_man_page(capsys) -> None:
    assert App.main(["claudeloop", "--help"]) == 0
    stdout = capsys.readouterr().out
    assert "NAME" in stdout
    assert "SYNOPSIS" in stdout
    assert "claudeloop run" in stdout
    assert "SEE ALSO" in stdout


def test_help_flag_lists_all_commands(capsys) -> None:
    """Installed entry point uses main(), which renders the manual for root --help."""
    assert App.main(["claudeloop", "--help"]) == 0
    stdout = _plain(capsys.readouterr().out)
    for command in (
        "run",
        "resume",
        "sessions",
        "doctor",
        "api",
        "stop",
        "prompt",
        "logs",
        "status",
        "snapshot",
        "runs",
        "savepoints",
        "unwind",
        "reset",
        "watch",
        "permission-mode",
        "attach",
        "memory",
        "chat",
        "response",
    ):
        assert command in stdout
    assert "EXIT STATUS" in stdout
    assert "50 MiB" in stdout


def test_no_args_shows_help_rather_than_a_traceback() -> None:
    # no_args_is_help=True in cli/app.py: Click's test runner deliberately
    # raises SystemExit(2) for this case (its own bookkeeping for "no
    # subcommand given"), distinct from an unhandled application exception —
    # what actually matters is that help rendered, not a stack trace.
    result = _invoke()
    assert isinstance(result.exception, SystemExit)
    assert "Usage:" in _plain(result.output)


def test_run_requires_an_existing_plan_file() -> None:
    result = _invoke("run", "/does/not/exist.md")
    assert result.exit_code != 0


def test_run_help() -> None:
    result = _invoke("run", "--help")
    assert result.exit_code == 0
    assert "PLAN_FILE" in _plain(result.stdout)


def test_resume_help() -> None:
    result = _invoke("resume", "--help")
    assert result.exit_code == 0
    assert "--session-id" in _plain(result.stdout)


def test_sessions_help() -> None:
    result = _invoke("sessions", "--help")
    assert result.exit_code == 0


def test_doctor_help() -> None:
    result = _invoke("doctor", "--help")
    assert result.exit_code == 0


def test_api_dispatch_via_main() -> None:
    called: list[list[str]] = []

    class _FakeGroup:
        def main(self, *, args: list[str], prog_name: str, standalone_mode: bool) -> None:
            called.append(args)

    argv = ["claudeloop", "api", "models", "list", "--help"]
    assert App.main(argv, api_group=_FakeGroup) == 0
    assert called == [["models", "list", "--help"]]


def test_api_stub_direct_invocation() -> None:
    """Invoking the ``app`` Typer object directly with ``api`` (bypassing the
    special-cased ``main()`` dispatch) hits the registered stub command,
    which shells out to the real generated click group for --help."""
    result = _invoke("api")
    assert result.exit_code == 0
    plain = _plain(result.output)
    assert "Usage" in plain


def test_main_api_click_exit_propagates_as_system_exit() -> None:
    class _FakeGroup:
        def main(self, *, args: list[str], prog_name: str, standalone_mode: bool) -> None:
            raise click.exceptions.Exit(3)

    with pytest.raises(SystemExit) as raised:
        App.main(["claudeloop", "api", "models", "list"], api_group=_FakeGroup)
    assert raised.value.code == 3


def test_main_dispatches_non_api_commands_to_app() -> None:
    calls: list[dict[str, object]] = []

    def _fake_app(*, args: list[str], prog_name: str) -> None:
        calls.append({"args": args, "prog_name": prog_name})

    assert App.main(["claudeloop", "status"], run=_fake_app) == 0
    assert calls == [{"args": ["status"], "prog_name": "claudeloop"}]
