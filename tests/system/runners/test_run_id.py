# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The shared run id (ADR-0046 section 10)."""

import ast
import inspect
import sys
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from vibey.domain.runners.services.interfaces.run_id_interface import RunIdInterface
from vibey.domain.runners.services.run_id import RunId


def test_parse_accepts_a_plain_id_and_strips_whitespace() -> None:
    assert RunId.parse(" run-1.a_b ") == RunId("run-1.a_b")


def test_parse_accepts_128_characters_and_refuses_129() -> None:
    assert RunId.parse("a" * 128).value == "a" * 128
    with pytest.raises(ValueError):
        RunId.parse("a" * 129)


@pytest.mark.parametrize("raw", ["../..", ".hidden", "a/b", "", "   ", "-lead"])
def test_parse_refuses_what_could_leave_the_runs_directory(raw: str) -> None:
    with pytest.raises(ValueError):
        RunId.parse(raw)


def test_the_message_names_the_raw_value() -> None:
    with pytest.raises(ValueError) as raised:
        RunId.parse("../..")
    assert str(raised.value) == (
        "invalid run id '../..': must be 1-128 characters of letters, digits, '.', '_' or '-', "
        "and start with a letter or digit"
    )


def test_run_id_is_a_frozen_value() -> None:
    run_id = RunId("x")
    with pytest.raises(FrozenInstanceError):
        run_id.value = "y"  # type: ignore[misc]
    assert RunId("x") == run_id
    assert hash(RunId("x")) == hash(run_id)


def test_run_id_satisfies_its_interface() -> None:
    assert isinstance(RunId("x"), RunIdInterface)


def test_the_domain_imports_only_the_standard_library() -> None:
    root = Path(inspect.getfile(RunId)).parent
    foreign: list[str] = []
    for source in sorted(root.rglob("*.py")):
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            else:
                continue
            for name in names:
                top = name.split(".")[0]
                own = name == "vibey.domain" or name.startswith("vibey.domain.")
                if top not in sys.stdlib_module_names and not own:
                    foreign.append(f"{source.name}: {name}")
    assert foreign == []
