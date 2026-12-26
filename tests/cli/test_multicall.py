# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One executable for every console script, chosen by the name it is run as or by `--as` (#700)."""

import sys
import tomllib
from importlib.metadata import version
from pathlib import Path

import pytest

from vibey.cli.engine.services.entry_point_resolver import EntryPointResolver
from vibey.cli.engine.services.interfaces.entry_point_resolver_interface import (
    EntryPointResolverInterface,
)
from vibey.cli.engine.services.interfaces.multi_call_dispatcher_interface import (
    MultiCallDispatcherInterface,
)
from vibey.cli.engine.services.multi_call_dispatcher import MultiCallDispatcher

MANIFEST = Path(__file__).parents[2] / "pyproject.toml"


class _Recorder:
    """A resolver whose target records `sys.argv` and returns a scripted value."""

    def __init__(self, result: object = None, error: BaseException | None = None) -> None:
        self.result = result
        self.error = error
        self.targets: list[str] = []
        self.seen: list[list[str]] = []

    def resolve(self, target: str):
        self.targets.append(target)

        def run() -> object:
            self.seen.append(list(sys.argv))
            if self.error is not None:
                raise self.error
            return self.result

        return run


def test_the_table_is_the_manifests_console_scripts():
    declared = tomllib.loads(MANIFEST.read_text(encoding="utf-8"))["project"]["scripts"]
    assert list(MultiCallDispatcher.CONSOLE_SCRIPTS.items()) == list(declared.items())


def test_every_target_in_the_table_resolves():
    for target in MultiCallDispatcher.CONSOLE_SCRIPTS.values():
        assert callable(EntryPointResolver().resolve(target)), target


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["/usr/bin/claudeloop", "--version"], ("claudeloop", ["--version"])),
        (["C:/tools/codexloop.EXE", "run"], ("codexloop", ["run"])),
        (["vibey.exe", "--as", "vibey-gh", "doctor"], ("vibey-gh", ["doctor"])),
        (["vibey-2.1.0-linux-x86_64", "--help"], ("vibey", ["--help"])),
        ([], ("vibey", [])),
    ],
)
def test_which_script_an_invocation_names(argv, expected):
    assert MultiCallDispatcher().command_for(argv) == expected


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["vibey", "--as"], "--as needs a command name"),
        (["vibey", "--as", "nope"], "unknown command 'nope'"),
    ],
)
def test_as_without_a_known_name_exits_2_and_lists_the_choices(argv, message, capsys):
    assert MultiCallDispatcher().main(argv) == 2
    error = capsys.readouterr().err
    assert error.startswith(f"vibey: {message}; one of: vibey, claudeloop")
    assert "gptossloop" in error


def test_the_target_sees_its_own_name_and_argv_is_restored():
    recorder = _Recorder()
    before = list(sys.argv)
    assert MultiCallDispatcher(resolver=recorder).main(["/x/vibey-gh", "check"]) == 0
    assert recorder.seen == [["vibey-gh", "check"]]
    assert recorder.targets == [MultiCallDispatcher.CONSOLE_SCRIPTS["vibey-gh"]]
    assert sys.argv == before


@pytest.mark.parametrize(("result", "code"), [(3, 3), (None, 0), ("x", 0), (True, 0)])
def test_an_int_result_is_the_exit_code_and_anything_else_is_zero(result, code):
    assert MultiCallDispatcher(resolver=_Recorder(result)).main(["vibey"]) == code


def test_system_exit_from_the_target_propagates_and_argv_is_still_restored():
    before = list(sys.argv)
    with pytest.raises(SystemExit):
        MultiCallDispatcher(resolver=_Recorder(error=SystemExit(4))).main(["vibey"])
    assert sys.argv == before


def test_the_real_vibey_prints_its_version(capsys):
    with pytest.raises(SystemExit) as exit_info:
        MultiCallDispatcher().main(["vibey", "--version"])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"vibey-engine {version('vibey-engine')}"


def test_the_classes_satisfy_their_interfaces():
    assert isinstance(EntryPointResolver(), EntryPointResolverInterface)
    assert isinstance(MultiCallDispatcher(), MultiCallDispatcherInterface)
