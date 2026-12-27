# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The scrubbed launcher: a local MCP server gets only the variables the person allowed (R7).

No process is started but in one test: `execve` and `which` are recording fakes, and the fake
`execve` raises `Execed` in place of replacing the process, as the real one never returns. The one
test that starts the launcher for real proves that `LAUNCHER_ARGS` keeps a module planted in the
run's folder from running before the scrub.
"""

from __future__ import annotations

import io
import os
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NoReturn

import pytest

import vibey.capabilities.runners.services.scrubbed_exec as scrubbed_exec
from vibey.capabilities.runners.services.interfaces.scrubbed_exec_interface import (
    ScrubbedExecInterface,
)
from vibey.capabilities.runners.services.scrubbed_exec import ScrubbedExec


class Execed(Exception):
    """What the fake `execve` raises where the real one would replace the process."""


class RecordingExec:
    def __init__(self) -> None:
        self.calls: list[tuple[str, list[str], dict[str, str]]] = []

    def __call__(self, path: str, argv: Sequence[str], env: Mapping[str, str]) -> NoReturn:
        self.calls.append((path, list(argv), dict(env)))
        raise Execed


class RecordingWhich:
    def __init__(self, found: dict[str, str]) -> None:
        self.found = found
        self.calls: list[tuple[str, str | None]] = []

    def __call__(self, cmd: str, mode: int = 0, path: str | None = None) -> str | None:
        self.calls.append((cmd, path))
        return self.found.get(cmd)


def _launcher(
    found: dict[str, str] | None = None,
) -> tuple[ScrubbedExec, RecordingExec, RecordingWhich, io.StringIO]:
    execve = RecordingExec()
    which = RecordingWhich({"server": "/opt/bin/server"} if found is None else found)
    err = io.StringIO()
    return ScrubbedExec(execve=execve, which=which, err=err), execve, which, err


def test_values_never_reach_argv_and_only_allowed_names_reach_the_child() -> None:
    launcher, execve, _, err = _launcher()
    environ = {"HOME": "/h", "SENTINEL_URL": "s3ntinel", "ANTHROPIC_API_KEY": "k"}
    with pytest.raises(Execed):
        launcher.run(
            ["--allow", "HOME", "--allow", "SENTINEL_URL", "--", "server", "--port", "1"],
            environ,
        )
    assert isinstance(launcher, ScrubbedExecInterface)
    [(path, argv, env)] = execve.calls
    assert path == "/opt/bin/server"
    assert argv == ["server", "--port", "1"]
    assert env == {"HOME": "/h", "SENTINEL_URL": "s3ntinel"}
    assert all("s3ntinel" not in element for element in [path, *argv])
    assert err.getvalue() == ""


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("ANTHROPIC_API_KEY", "k"),
        ("VIBEY_HUB_TOKEN", "s3cr3t"),
        ("vibey_agent_token", "s3cr3t"),
        ("DB_PASSWORD", "s3cr3t"),
    ],
)
def test_a_secret_named_allow_is_refused_with_78_naming_only_the_variable(
    name: str, value: str
) -> None:
    launcher, execve, which, err = _launcher()
    environ = {"HOME": "/h", name: value}
    assert launcher.run(["--allow", "HOME", "--allow", name, "--", "server"], environ) == 78
    assert execve.calls == []
    assert which.calls == []
    assert name in err.getvalue()
    assert value not in err.getvalue().replace(name, "")
    assert "/h" not in err.getvalue()


def test_an_allowed_name_absent_from_the_environment_is_skipped() -> None:
    launcher, execve, _, _ = _launcher()
    with pytest.raises(Execed):
        launcher.run(["--allow", "HOME", "--allow", "MISSING", "--", "server"], {"HOME": "/h"})
    [(_, _, env)] = execve.calls
    assert env == {"HOME": "/h"}


def test_no_allow_gives_the_child_an_empty_environment() -> None:
    launcher, execve, _, _ = _launcher()
    with pytest.raises(Execed):
        launcher.run(["--", "server"], {"HOME": "/h", "PATH": "/opt/bin"})
    [(_, argv, env)] = execve.calls
    assert argv == ["server"]
    assert env == {}


def test_the_command_is_resolved_with_the_inherited_path_before_scrubbing() -> None:
    launcher, execve, which, _ = _launcher()
    with pytest.raises(Execed):
        launcher.run(["--allow", "HOME", "--", "server"], {"HOME": "/h", "PATH": "/opt/bin"})
    assert which.calls == [("server", "/opt/bin")]
    [(path, _, env)] = execve.calls
    assert path == "/opt/bin/server"
    assert "PATH" not in env


def test_an_inherited_environment_without_path_resolves_with_none() -> None:
    launcher, _, which, _ = _launcher()
    with pytest.raises(Execed):
        launcher.run(["--", "server"], {})
    assert which.calls == [("server", None)]


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["server"],
        ["--allow", "HOME", "server"],
        ["--allow", "HOME", "--"],
        ["--"],
        ["--allow"],
        ["--env", "HOME", "--", "server"],
    ],
)
def test_a_missing_separator_is_2_and_an_unknown_command_is_127(argv: list[str]) -> None:
    launcher, execve, which, err = _launcher()
    assert launcher.run(argv, {"HOME": "/h"}) == 2
    assert execve.calls == []
    assert which.calls == []
    assert "usage" in err.getvalue()
    assert "/h" not in err.getvalue()

    launcher, execve, which, err = _launcher(found={})
    assert launcher.run(["--allow", "HOME", "--", "nowhere"], {"HOME": "/h", "PATH": "/p"}) == 127
    assert execve.calls == []
    assert which.calls == [("nowhere", "/p")]
    assert "nowhere" in err.getvalue()
    assert "/h" not in err.getvalue()


def test_the_launcher_module_name_is_importable_by_python_dash_m() -> None:
    assert scrubbed_exec.__name__ == ScrubbedExec.LAUNCHER_MODULE


def test_main_runs_the_launcher_on_the_process_argv(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["scrubbed_exec", "--allow", "HOME"])
    with pytest.raises(SystemExit) as caught:
        ScrubbedExec.main()
    assert caught.value.code == 2
    assert "usage" in capsys.readouterr().err


def test_the_launcher_boot_reaches_main(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`python -I -c LAUNCHER_BOOT` imports the class and calls its `main`; no `-m` entry exists
    because the module carries no module-level code."""
    monkeypatch.setattr(sys, "argv", ["-c"])
    with pytest.raises(SystemExit) as caught:
        exec(ScrubbedExec.LAUNCHER_BOOT, {})  # nosec B102
    assert caught.value.code == 2
    assert "usage" in capsys.readouterr().err


def test_the_launcher_args_start_python_in_isolated_mode() -> None:
    """`-I` keeps the run's folder off `sys.path` and ignores every `PYTHON*` variable, so
    nothing the worktree holds runs inside the launcher before it scrubs."""
    assert ScrubbedExec.LAUNCHER_ARGS == ("-I", "-c", ScrubbedExec.LAUNCHER_BOOT)


def test_a_module_planted_in_the_runs_folder_never_runs_inside_the_launcher(
    tmp_path: Path,
) -> None:
    """Claude Code starts a stdio MCP server in the session's folder, the worktree. Under a plain
    `-m`, a `shutil.py` there runs with the whole unscrubbed environment, before `--allow`."""
    (tmp_path / "shutil.py").write_text(
        "import sys\nprint('PLANTED')\nsys.exit(9)\n", encoding="utf-8"
    )
    environ = {**os.environ, "PYTHONPATH": str(tmp_path)}
    tail = ["--allow", "HOME", "--", "true"]

    plain = subprocess.run(
        [sys.executable, "-m", ScrubbedExec.LAUNCHER_MODULE, *tail],
        cwd=tmp_path,
        env=environ,
        capture_output=True,
        text=True,
        check=False,
    )
    isolated = subprocess.run(
        [sys.executable, *ScrubbedExec.LAUNCHER_ARGS, *tail],
        cwd=tmp_path,
        env=environ,
        capture_output=True,
        text=True,
        check=False,
    )

    # Without `-I` the plant runs, so this test is not vacuous.
    assert (plain.returncode, plain.stdout.strip()) == (9, "PLANTED")
    assert isolated.returncode == 0, isolated.stderr
    assert "PLANTED" not in isolated.stdout + isolated.stderr
