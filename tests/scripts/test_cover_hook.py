# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""scripts/cover_hook.py: the authoring hook that shows the author what an edit leaves uncovered."""

from __future__ import annotations

import io
import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from scripts import cover_hook as ch
from scripts.interfaces.cover_hook_interface import HookResult, HookRunnerInterface


class Scripted(HookRunnerInterface):
    def __init__(self, result: HookResult) -> None:
        self.result = result
        self.calls: list[tuple[list[str], float]] = []

    def run(self, argv: Sequence[str], *, timeout: float) -> HookResult:
        self.calls.append((list(argv), timeout))
        return self.result


def event(path: str, tool: str = "Edit") -> dict[str, object]:
    return {"tool_name": tool, "tool_input": {"file_path": path}}


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "src" / "vibey" / "domain").mkdir(parents=True)
    (tmp_path / ".vibey").mkdir()
    (tmp_path / ch.MAP_PATH).write_text("{}", encoding="utf-8")
    return tmp_path


def hook(root: Path, result: HookResult | None = None) -> tuple[ch.CoverHook, Scripted]:
    runner = Scripted(result or HookResult(0))
    return ch.CoverHook(root=root, runner=runner, timeout=5.0), runner


@pytest.mark.parametrize("tool", ["Edit", "Write", "MultiEdit"])
def test_an_edit_of_a_source_file_is_the_target(root: Path, tool: str) -> None:
    target = hook(root)[0].target(event(str(root / "src/vibey/domain/rotation.py"), tool))
    assert target == "src/vibey/domain/rotation.py"


@pytest.mark.parametrize(
    "case",
    [
        {"tool_name": "Read", "tool_input": {"file_path": "src/vibey/domain/x.py"}},
        {"tool_name": "Edit", "tool_input": "not a table"},
        {"tool_name": "Edit", "tool_input": {}},
        {"tool_name": "Edit", "tool_input": {"file_path": ""}},
        event("src/vibey/domain/README.md"),
        event("tests/domain/test_x.py"),
        event("src/vibey/domain/test_x.py"),
        event("src/vibey/domain/x_test.py"),
        event("src/vibey/conftest.py"),
        event("src/vibey_tools/gh/vibey_gh/cli.py"),
        event("/somewhere/else/src/vibey/domain/x.py"),
    ],
)
def test_anything_else_is_not_checked(root: Path, case: dict[str, object]) -> None:
    assert hook(root)[0].target(case) is None
    assert hook(root)[0].run(case) == ""


def test_a_relative_path_is_read_from_the_root(root: Path) -> None:
    assert hook(root)[0].target(event("src/vibey/domain/x.py")) == "src/vibey/domain/x.py"


def test_a_covered_edit_says_nothing_and_runs_only_that_file(root: Path) -> None:
    covered, runner = hook(root)
    assert covered.run(event("src/vibey/domain/x.py")) == ""
    assert runner.calls == [
        (
            [
                "uv",
                "run",
                "--extra",
                "dev",
                "vibey-gh",
                "cover-changed",
                "--files",
                "src/vibey/domain/x.py",
            ],
            5.0,
        )
    ]


def test_an_uncovered_edit_shows_the_lines_and_asks_for_the_test(root: Path) -> None:
    result = HookResult(1, "src/vibey/domain/x.py:9  uncovered (line not executed)\n")
    message = hook(root, result)[0].run(event("src/vibey/domain/x.py"))
    assert "leaves lines or branches nothing covers" in message
    assert "src/vibey/domain/x.py:9  uncovered (line not executed)" in message
    assert message.endswith("Write the test that covers them.")


def test_a_check_that_could_not_be_made_says_so(root: Path) -> None:
    message = hook(root, HookResult(2, "no diff\n"))[0].run(event("src/vibey/domain/x.py"))
    assert "could not be checked" in message and "no diff" in message


def test_a_timeout_is_reported_with_the_command_to_run_by_hand(root: Path) -> None:
    message = hook(root, HookResult(-1, "", timed_out=True))[0].run(event("src/vibey/domain/x.py"))
    assert "did not finish in 5s" in message
    assert "vibey-gh cover-changed --files src/vibey/domain/x.py" in message


def test_with_no_map_it_does_not_start_the_whole_suite(root: Path) -> None:
    (root / ch.MAP_PATH).unlink()
    quiet, runner = hook(root)
    message = quiet.run(event("src/vibey/domain/x.py"))
    assert ch.BUILD_COMMAND in message and runner.calls == []


def test_main_answers_with_additional_context_and_never_blocks(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], root: Path
) -> None:
    class Always(ch.CoverHook):
        def run(self, event: dict[str, object]) -> str:  # type: ignore[override]
            return "uncovered"

    monkeypatch.setattr(ch, "CoverHook", Always)
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(event("src/vibey/domain/x.py"))))
    assert ch.main() == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["hookSpecificOutput"] == {
        "hookEventName": "PostToolUse",
        "additionalContext": "uncovered",
    }


@pytest.mark.parametrize("stdin", ["", "not json", "[1]"])
def test_main_is_quiet_for_anything_that_is_not_an_event(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], stdin: str
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
    assert ch.main() == 0
    assert capsys.readouterr().out == ""


def test_the_default_runner_reports_status_and_kills_a_command_that_overruns(
    tmp_path: Path,
) -> None:
    runner = ch.SubprocessHookRunner(tmp_path)
    assert runner.run(["python3", "-c", "print('hi')"], timeout=30) == HookResult(0, "hi\n")
    assert runner.run(["python3", "-c", "raise SystemExit(1)"], timeout=30).returncode == 1
    slow = runner.run(["python3", "-c", "import time; time.sleep(30)"], timeout=0.5)
    assert slow.timed_out and slow.returncode == -1
