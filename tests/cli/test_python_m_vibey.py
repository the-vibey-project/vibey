# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""`python -m vibey` runs the CLI, and `vibey test` is registered (issue #463)."""

import os
import subprocess
import sys

from typer.testing import CliRunner

from vibey.cli.engine.controllers.main import Main


def _python_m_vibey(*args: str) -> subprocess.CompletedProcess[str]:
    environ = {
        name: value
        for name, value in os.environ.items()
        if name not in ("VIBEY_HARNESS_RUN", "VIBEY_HARNESS_ROUTE")
    }
    environ["_TYPER_FORCE_DISABLE_TERMINAL"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "vibey", *args], capture_output=True, text=True, env=environ
    )


def test_python_m_vibey_prints_the_version() -> None:
    result = _python_m_vibey("--version")
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("vibey")


def test_python_m_vibey_lists_the_test_group() -> None:
    result = _python_m_vibey("test", "--help")
    assert result.returncode == 0, result.stderr
    assert "run" in result.stdout


def test_the_test_group_is_registered_on_the_app() -> None:
    runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})
    result = runner.invoke(Main.app, ["test", "--help"])
    assert result.exit_code == 0, result.output
    assert "run" in result.output
