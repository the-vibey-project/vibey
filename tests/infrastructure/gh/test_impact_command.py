# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh test-impact build` and `select`, and `vibey-gh cover-changed`, command by command.

Git is real (a throwaway repository), because what a change looks like is git's to say; pytest
and `coverage json` are scripted, so these run in a blink. The one real instrumented run is the
end-to-end test.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

import pytest

from tests.infrastructure.gh.test_impact_git import (  # noqa: F401 - `clone` is a fixture
    clone,
    git,
    write,
)
from tests.infrastructure.gh.test_impact_map import coverage_db
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.command_result import CommandResult
from vibey.infrastructure.gh.models.impact_report import ImpactReport
from vibey.infrastructure.gh.repositories.impact_map_store import ImpactMapStore
from vibey.infrastructure.gh.services.cover_changed_command import CoverChangedCommand
from vibey.infrastructure.gh.services.impact_command import ImpactCommand
from vibey.infrastructure.gh.services.impact_map import ImpactMap
from vibey.infrastructure.gh.services.impact_wiring import ImpactWiring
from vibey.infrastructure.gh.services.interfaces.command_runner_interface import (
    CommandRunnerInterface,
)
from vibey.infrastructure.gh.services.interfaces.cover_changed_command_interface import (
    CoverChangedCommandInterface,
)
from vibey.infrastructure.gh.services.interfaces.impact_command_interface import (
    ImpactCommandInterface,
)
from vibey.infrastructure.gh.services.subprocess_runner import SubprocessRunner

Handler = Callable[[Sequence[str], Mapping[str, str]], CommandResult]


class RoutingRunner(CommandRunnerInterface):
    """Real git; scripted pytest and `coverage json`; every call remembered."""

    def __init__(self, pytest: Handler | None = None, coverage: Handler | None = None) -> None:
        self._real = SubprocessRunner()
        self._pytest = pytest or (lambda argv, env: CommandResult(0))
        self._coverage = coverage or (lambda argv, env: CommandResult(0))
        self.pytest_calls: list[tuple[list[str], dict[str, str]]] = []
        self.coverage_calls: list[list[str]] = []

    def run(
        self, argv: Sequence[str], cwd: Path, env: Mapping[str, str] | None = None
    ) -> CommandResult:
        if argv[0] == "git":
            return self._real.run(argv, cwd, env)
        if "pytest" in argv:
            self.pytest_calls.append((list(argv), dict(env or {})))
            return self._pytest(argv, env or {})
        self.coverage_calls.append(list(argv))
        return self._coverage(argv, env or {})


@pytest.fixture
def project(clone: Path) -> Path:  # noqa: F811 - the fixture is used by name
    write(clone, ".gitignore", ".vibey/\n")
    write(clone, "tests/test_a.py", "import a\n")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "project")
    return clone


def head(root: Path) -> str:
    return git(root, "rev-parse", "HEAD")


def write_map(root: Path, *, commit: str | None = None, dirty: bool = False) -> None:
    impact = ImpactMap(
        commit=commit or head(root),
        dirty=dirty,
        built_at="2026-12-19T00:00:00+00:00",
        sources={"src/a.py": ("tests/test_a.py",)},
        imports={},
    )
    ImpactMapStore().write(impact, root / ".vibey" / "test-impact.json")


def wiring(root: Path, runner: CommandRunnerInterface) -> ImpactWiring:
    return ImpactWiring.at(root, runner=runner)


# ------------------------------------------------------------------ build


def builds(rows: list[tuple[str, str, str]], returncode: int = 0) -> Handler:
    def handler(argv: Sequence[str], env: Mapping[str, str]) -> CommandResult:
        coverage_db(Path(env["COVERAGE_FILE"]), rows)
        return CommandResult(returncode, "collected\n")

    return handler


def test_build_runs_the_suite_once_with_contexts_and_writes_the_map(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [(str(project / "src" / "a.py"), "tests/test_a.py::test_x|run", "arc")]
    runner = RoutingRunner(pytest=builds(rows))
    status = ImpactCommand(wiring(project, runner), runner=runner, python="py").build(
        extra_args=["-x"]
    )
    assert status == 0
    argv, env = runner.pytest_calls[0]
    assert argv == [
        "py", "-m", "pytest", "-p", "no:cacheprovider",
        "--cov", "--cov-branch", "--cov-context=test", "--cov-report=", "-x",
    ]  # fmt: skip
    assert env["COVERAGE_FILE"].endswith(".vibey/test-impact-build/coverage")
    # A measurement needs its own run and data file: a queued run answers from the record and
    # hands its child neither `COVERAGE_FILE` nor `COVERAGE_CORE` (#748).
    assert env["VIBEY_HARNESS_ROUTE"] == "locked"
    # coverage's sys.monitoring core records a shared line under the first test only
    assert env["COVERAGE_CORE"] == "ctrace"
    loaded = ImpactMapStore().load(project / ".vibey" / "test-impact.json")
    assert loaded.sources == {"src/a.py": ("tests/test_a.py",)}
    assert loaded.commit == head(project) and not loaded.dirty
    assert "wrote .vibey/test-impact.json: 1 source files" in capsys.readouterr().out
    assert not (project / ".vibey" / "test-impact-build").exists()


def test_a_run_with_failing_tests_still_gives_a_map_and_says_so(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(project, "src/a.py", "dirty\n")  # the tree is dirty at the start
    runner = RoutingRunner(pytest=builds([], returncode=1))
    assert ImpactCommand(wiring(project, runner), runner=runner).build() == 0
    out = capsys.readouterr().out
    assert "a dirty tree: `select` will refuse this map" in out
    assert "some tests failed in the run" in out
    assert ImpactMapStore().load(project / ".vibey" / "test-impact.json").dirty


@pytest.mark.parametrize("returncode", [2, 3, 4, 5, 127])
def test_a_run_that_stopped_writes_no_map(
    project: Path, capsys: pytest.CaptureFixture[str], returncode: int
) -> None:
    runner = RoutingRunner(pytest=lambda argv, env: CommandResult(returncode, "boom\n", "why\n"))
    assert ImpactCommand(wiring(project, runner), runner=runner).build() == 1
    err = capsys.readouterr().err
    assert f"pytest exit {returncode}" in err and "no map was written" in err and "why" in err
    assert not (project / ".vibey" / "test-impact.json").exists()
    assert not (project / ".vibey" / "test-impact-build").exists()


def test_a_run_that_left_no_coverage_data_writes_no_map(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = RoutingRunner()
    assert ImpactCommand(wiring(project, runner), runner=runner).build() == 1
    assert "left no coverage data" in capsys.readouterr().err
    assert not (project / ".vibey" / "test-impact.json").exists()


def test_build_outside_a_repository_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = RoutingRunner()
    assert ImpactCommand(wiring(tmp_path, runner), runner=runner).build() == 1
    assert "vibey-gh: test-impact: git rev-parse HEAD failed" in capsys.readouterr().err


# ------------------------------------------------------------------ select


def test_select_prints_the_tests_one_per_line_and_the_reasons_on_stderr(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_map(project)
    write(project, "src/a.py", "edited\n")
    runner = RoutingRunner()
    assert (
        ImpactCommand(wiring(project, runner), runner=runner).select(base="HEAD", fmt="plain") == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "tests/test_a.py\n"
    assert "selected: src/a.py: its 1 covering test file(s) selected" in captured.err


def test_select_prints_full_for_any_doubt(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = RoutingRunner()  # no map was ever built
    assert (
        ImpactCommand(wiring(project, runner), runner=runner).select(base="HEAD", fmt="plain") == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "FULL\n"
    assert "FULL: no map at" in captured.err


def test_select_json_is_one_object(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_map(project)
    write(project, "pyproject.toml", "[x]\n")
    runner = RoutingRunner()
    assert (
        ImpactCommand(wiring(project, runner), runner=runner).select(base="HEAD", fmt="json") == 0
    )
    decided = json.loads(capsys.readouterr().out)
    assert decided["full"] is True and decided["changed"] == ["pyproject.toml"]
    assert decided["reasons"] == ["pyproject.toml: matches the full rule '**/pyproject.toml'"]


def test_a_map_built_on_another_branch_selects_full(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    git(project, "checkout", "-q", "-b", "side")
    write(project, "src/side.py", "s\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "side")
    write_map(project)  # built at `side`, which is not an ancestor of main
    runner = RoutingRunner()
    ImpactCommand(wiring(project, runner), runner=runner).select(base="main", fmt="json")
    assert "not an ancestor of main" in json.loads(capsys.readouterr().out)["reasons"][0]


def test_the_commands_satisfy_their_ports(project: Path) -> None:
    runner = RoutingRunner()
    assert isinstance(ImpactCommand(wiring(project, runner), runner=runner), ImpactCommandInterface)
    assert isinstance(
        CoverChangedCommand(wiring(project, runner), runner=runner), CoverChangedCommandInterface
    )


# ------------------------------------------------------------------ the command line


def test_select_through_the_cli_uses_the_default_base_and_json(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(project, ".github/test-impact.toml", '[select]\ndefault_base = "HEAD"\n')
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "policy")
    write_map(project)
    write(project, "src/a.py", "edited\n")
    assert Cli.main(["test-impact", "select", "--checkout", str(project), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["tests"] == ["tests/test_a.py"]


def test_a_broken_policy_file_selects_full_and_fails_a_build(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(project, ".github/test-impact.toml", "[select]\nfull = 3\n")
    assert Cli.main(["test-impact", "select", "--checkout", str(project)]) == 0
    captured = capsys.readouterr()
    assert captured.out == "FULL\n" and "the policy file is unusable" in captured.err
    assert Cli.main(["test-impact", "select", "--checkout", str(project), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["full"] is True
    assert Cli.main(["test-impact", "build", "--checkout", str(project)]) == 2
    assert "the policy file is unusable" in capsys.readouterr().err


def test_build_through_the_cli_hands_extra_arguments_to_pytest(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # A real pytest in an empty project: nothing is collected (exit 5), so no map is written.
    assert Cli.main(["test-impact", "build", "--checkout", str(project), "--", "-q", "empty"]) == 1
    assert "no map was written" in capsys.readouterr().err


# ------------------------------------------------------------------ cover-changed


def records(**files: Mapping[str, object]) -> Handler:
    """A `coverage json` that writes `{"files": ...}` to the `-o` path it is given."""

    def handler(argv: Sequence[str], env: Mapping[str, str]) -> CommandResult:
        out = Path(argv[argv.index("-o") + 1])
        out.write_text(json.dumps({"files": files}), encoding="utf-8")
        return CommandResult(0)

    return handler


def record(executed: list[int], missing: list[int], taken: list, untaken: list) -> dict:
    return {
        "executed_lines": executed,
        "missing_lines": missing,
        "executed_branches": taken,
        "missing_branches": untaken,
    }


def cover(
    root: Path,
    runner: RoutingRunner,
    capsys: pytest.CaptureFixture[str],
    *,
    files: Sequence[str] | None = None,
    fmt: str = "plain",
) -> tuple[int, str, str]:
    status = CoverChangedCommand(wiring(root, runner), runner=runner, python="py").run(
        base="HEAD", files=files, fmt=fmt
    )
    captured = capsys.readouterr()
    return status, captured.out, captured.err


def test_cover_changed_reports_each_uncovered_line_and_branch(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_map(project)
    write(project, "src/a.py", "1\n2\nnew3\nnew4\n5\nnew6\n")  # lines 3, 4 and 6 are new
    runner = RoutingRunner(
        coverage=records(
            **{str(project / "src" / "a.py"): record([3], [4], [[3, 4]], [[3, 6], [6, -6], [1, 2]])}
        )
    )
    status, out, _ = cover(project, runner, capsys)
    assert status == 1
    assert out.splitlines() == [
        "src/a.py:4  uncovered (line not executed)",
        "src/a.py:3  uncovered (branch to line 6 not taken)",
        "src/a.py:6  uncovered (branch to exit not taken)",
        (
            "vibey-gh: cover-changed: 3 uncovered of 2 changed lines and 3 branches in 1 files "
            "(1 test files)"
        ),
    ]
    argv, env = runner.pytest_calls[0]
    assert argv[-1] == "tests/test_a.py" and "--cov-report=" in argv
    assert "--cov-context=test" not in argv and "--collect-only" not in argv
    assert env["COVERAGE_FILE"].endswith(".vibey/cover-changed/coverage")
    assert env["VIBEY_HARNESS_ROUTE"] == "locked"
    assert not (project / ".vibey" / "cover-changed").exists()


def test_a_branch_of_an_uncovered_line_is_not_reported_twice(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_map(project)
    write(project, "src/a.py", "1\n2\n3\nnew4\n5\n6\n")
    runner = RoutingRunner(coverage=records(**{"src/a.py": record([], [4], [], [[4, 5], [4, 6]])}))
    status, out, _ = cover(project, runner, capsys)
    assert status == 1 and out.count("src/a.py:4") == 1


def test_cover_changed_is_quiet_and_exits_zero_when_everything_changed_is_covered(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_map(project)
    write(project, "src/a.py", "1\n2\n3\nnew4\n5\n6\n")
    runner = RoutingRunner(coverage=records(**{"src/a.py": record([1, 4], [], [[4, 5]], [[1, 2]])}))
    status, out, _ = cover(project, runner, capsys)
    assert status == 0
    assert (
        out
        == "vibey-gh: cover-changed: ok: 1 changed lines and 1 branches in 1 files covered (1 test files)\n"
    )


def test_cover_changed_json_carries_the_selection(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_map(project)
    write(project, "src/a.py", "1\n2\n3\nnew4\n5\n6\n")
    runner = RoutingRunner(coverage=records(**{"src/a.py": record([], [4], [], [])}))
    status, out, _ = cover(project, runner, capsys, fmt="json")
    report = json.loads(out)
    assert status == 1 and report["exit"] == 1 and report["ok"] is False
    assert report["uncovered"] == [{"path": "src/a.py", "line": 4, "kind": "line"}]
    assert report["selection"]["tests"] == ["tests/test_a.py"]
    assert report["checked"] == ["src/a.py"] and report["lines"] == 1


def test_no_changed_source_lines_is_a_quiet_success_that_runs_nothing(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(project, "docs/x.md", "x\nmore\n")
    write(project, "src/test_helper_but_a_test.py", "t\n")  # a test file is not source
    runner = RoutingRunner()
    status, out, _ = cover(project, runner, capsys)
    assert status == 0 and runner.pytest_calls == []
    assert out == "vibey-gh: cover-changed: ok: no changed source lines\n"


def test_a_full_selection_runs_the_whole_suite(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # No map: every doubt is the full suite, so pytest gets no paths at all.
    write(project, "src/a.py", "1\n2\n3\nnew4\n5\n6\n")
    runner = RoutingRunner(coverage=records(**{"src/a.py": record([4], [], [], [])}))
    status, out, _ = cover(project, runner, capsys)
    assert status == 0 and "(the full suite)" in out
    assert runner.pytest_calls[0][0][-1] == "--cov-report="


def test_a_selection_that_names_no_test_only_collects(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_map(project)
    write(project, "src/new.py", "def f():\n    return 1\n")  # new, and no test names it
    runner = RoutingRunner(coverage=records(**{"src/new.py": record([], [1, 2], [], [])}))
    status, out, _ = cover(project, runner, capsys)
    assert status == 1 and runner.pytest_calls[0][0][-1] == "--collect-only"
    assert "src/new.py:1  uncovered (line not executed)" in out
    assert "src/new.py:2  uncovered (line not executed)" in out


def test_files_limits_the_check_and_leaves_out_the_always_paths(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(project, ".github/test-impact.toml", '[tests]\nalways = ["tests/test_a.py", "docs"]\n')
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "policy")
    write_map(project)
    write(project, "src/a.py", "1\n2\n3\nnew4\n5\n6\n")
    write(project, "src/b.py", "new b\n")
    runner = RoutingRunner(coverage=records(**{"src/a.py": record([4], [], [], [])}))
    status, out, _ = cover(project, runner, capsys, files=[str(project / "src" / "a.py")])
    assert status == 0 and "1 files" in out
    assert runner.pytest_calls[0][0][-1] == "tests/test_a.py"


def test_failing_selected_tests_fail_the_check_and_show_their_output(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_map(project)
    write(project, "src/a.py", "1\n2\n3\nnew4\n5\n6\n")
    runner = RoutingRunner(pytest=lambda argv, env: CommandResult(1, "FAILED test_a\n"))
    status, out, err = cover(project, runner, capsys)
    assert status == 1 and "FAILED test_a" in err
    assert out == "vibey-gh: cover-changed: failed: the selected tests failed (pytest exit 1)\n"
    assert runner.coverage_calls == []


def test_a_coverage_report_that_cannot_be_made_is_exit_two(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_map(project)
    write(project, "src/a.py", "1\n2\n3\nnew4\n5\n6\n")
    failing = RoutingRunner(coverage=lambda argv, env: CommandResult(1, "", "No data to report."))
    status, out, _ = cover(project, failing, capsys)
    assert status == 2 and "`coverage json` failed (1): No data to report." in out
    silent = RoutingRunner()  # reports success and writes no file
    status, out, _ = cover(project, silent, capsys)
    assert status == 2 and "the coverage report cannot be read" in out


def test_changed_files_the_suite_does_not_measure_are_named_and_never_pass_silently(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_map(project)
    write(project, "src/a.py", "1\n2\n3\nnew4\n5\n6\n")
    runner = RoutingRunner(coverage=records(**{"src/other.py": record([1], [], [], [])}))
    status, out, err = cover(project, runner, capsys)
    assert status == 2 and "none of the changed files is measured" in out
    assert "not measured by this suite: src/a.py" in err
    mixed = RoutingRunner(coverage=records(**{"src/a.py": record([4], [], [], [])}))
    write(project, "src/b.py", "new\n")  # changed and unmeasured, beside a measured file
    git(project, "add", "src/b.py")
    status, out, err = cover(project, mixed, capsys)
    assert status == 0 and "not measured by this suite: src/b.py" in err and "ok:" in out


def test_a_base_that_does_not_exist_is_exit_two(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = RoutingRunner()
    status = CoverChangedCommand(wiring(project, runner), runner=runner).run(
        base="no-such-ref", files=None, fmt="plain"
    )
    assert status == 2 and "merge-base" in capsys.readouterr().out


def test_cover_changed_through_the_cli(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write(project, ".github/test-impact.toml", '[select]\ndefault_base = "HEAD"\n')
    write(project, "docs/x.md", "x\nmore\n")
    assert Cli.main(["cover-changed", "--checkout", str(project), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["message"] == "no changed source lines"
    write(project, ".github/test-impact.toml", "[map]\nnope = 1\n")
    assert Cli.main(["cover-changed", "--checkout", str(project)]) == 2
    assert "the policy file is unusable" in capsys.readouterr().out


def test_the_summary_without_a_selection_says_no_tests() -> None:
    line = CoverChangedCommand._summary(ImpactReport(False, uncovered=({"x": 1},)), 1)
    assert line.endswith("(no tests)") and "1 uncovered" in line


# ------------------------------------------------------------------ the tier wiring


def test_build_from_data_folds_an_existing_run_and_runs_nothing(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = project / "recorded"
    rows = [(str(project / "src" / "a.py"), "tests/test_a.py::test_x|run", "arc")]
    coverage_db(data, rows)
    runner = RoutingRunner()
    status = ImpactCommand(wiring(project, runner), runner=runner).build(from_data=Path("recorded"))
    assert status == 0 and runner.pytest_calls == []
    assert "wrote .vibey/test-impact.json: 1 source files" in capsys.readouterr().out
    loaded = ImpactMapStore().load(project / ".vibey" / "test-impact.json")
    assert loaded.sources == {"src/a.py": ("tests/test_a.py",)}


def test_build_from_data_that_is_missing_writes_no_map(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = RoutingRunner()
    status = ImpactCommand(wiring(project, runner), runner=runner).build(
        from_data=Path("not-there")
    )
    assert status == 1 and "left no coverage data" in capsys.readouterr().err
    assert not (project / ".vibey" / "test-impact.json").exists()


def test_build_from_data_through_the_cli(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rows = [(str(project / "src" / "a.py"), "tests/test_a.py::t|run", "arc")]
    coverage_db(project / "recorded", rows)
    argv = ["test-impact", "build", "--checkout", str(project), "--from-data", "recorded"]
    assert Cli.main(argv) == 0
    assert "wrote .vibey/test-impact.json" in capsys.readouterr().out


def test_run_selection_runs_the_selected_tests_when_no_source_line_changed(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_map(project)
    write(project, "tests/test_a.py", "import a\n\n\ndef test_new():\n    pass\n")
    runner = RoutingRunner()
    status = CoverChangedCommand(wiring(project, runner), runner=runner, python="py").run(
        base="HEAD", files=None, fmt="plain", run_selection=True
    )
    assert status == 0
    argv, _ = runner.pytest_calls[0]
    assert argv[-1] == "tests/test_a.py" and "--collect-only" not in argv
    assert "no changed source lines; ran 1 test files" in capsys.readouterr().out


def test_run_selection_runs_the_whole_suite_when_the_selection_is_full(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(project, "pyproject.toml", "[project]\nname = 'x'\n")  # no map: every doubt is full
    runner = RoutingRunner()
    status = CoverChangedCommand(wiring(project, runner), runner=runner, python="py").run(
        base="HEAD", files=None, fmt="json", run_selection=True
    )
    assert status == 0 and runner.pytest_calls[0][0][-1] == "--cov-report="
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] is True and report["selection"]["full"] is True


@pytest.mark.parametrize("run_selection", [True, False])
def test_a_full_suite_fallback_says_why_before_the_tests_run(
    project: Path, capsys: pytest.CaptureFixture[str], run_selection: bool
) -> None:
    # A job cancelled at its time limit never reaches the summary line, so the reason the
    # selection widened to everything has to be out before pytest starts.
    changed = "pyproject.toml" if run_selection else "src/a.py"
    write(project, changed, "1\n2\n3\nnew4\n5\n6\n")  # no map: every doubt is full
    seen: list[str] = []

    class Watching(RoutingRunner):
        def run(self, argv, cwd=None, env=None):  # type: ignore[no-untyped-def]
            if "pytest" in argv:
                seen.append(capsys.readouterr().err)
            return super().run(argv, cwd, env)

    runner = Watching(coverage=records(**{"src/a.py": record([4], [], [], [])}))
    CoverChangedCommand(wiring(project, runner), runner=runner, python="py").run(
        base="HEAD", files=None, fmt="plain", run_selection=run_selection
    )
    (before,) = seen
    assert before.startswith("vibey-gh: cover-changed: running the full suite: no map at ")


def test_run_selection_fails_when_the_selected_tests_fail(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(project, "pyproject.toml", "[project]\nname = 'x'\n")
    runner = RoutingRunner(pytest=lambda argv, env: CommandResult(1, "FAILED tests/x\n"))
    status = CoverChangedCommand(wiring(project, runner), runner=runner, python="py").run(
        base="HEAD", files=None, fmt="plain", run_selection=True
    )
    captured = capsys.readouterr()
    assert status == 1 and "FAILED tests/x" in captured.err
    assert "the selected tests failed (pytest exit 1; the full suite)" in captured.out


def test_run_selection_through_the_cli(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write(project, ".github/test-impact.toml", '[select]\ndefault_base = "HEAD"\n')
    write(project, "docs/x.md", "x\nmore\n")
    # No map, so the doc change selects the full suite. The real pytest cannot even import the
    # project's one test (exit 2): a run that did not pass must not pass the check.
    assert Cli.main(["cover-changed", "--checkout", str(project), "--run-selection"]) == 1
    out = capsys.readouterr().out
    assert "the selected tests failed (pytest exit" in out and "the full suite)" in out


def test_cover_changed_with_data_that_is_not_there_is_exit_two_never_a_pass(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(project, "src/a.py", "1\n2\n3\nnew4\n5\n6\n")
    runner = RoutingRunner()
    status = CoverChangedCommand(wiring(project, runner), runner=runner, python="py").run(
        base="HEAD", files=None, fmt="plain", data=Path("not-there")
    )
    assert status == 2 and "no coverage data at not-there" in capsys.readouterr().out
    assert not runner.pytest_calls


def test_cover_changed_with_data_and_no_changed_source_line_passes_without_reading_it(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = RoutingRunner()
    status = CoverChangedCommand(wiring(project, runner), runner=runner, python="py").run(
        base="HEAD", files=None, fmt="plain", data=Path("not-there")
    )
    assert status == 0 and "no changed source lines" in capsys.readouterr().out
    assert not runner.pytest_calls
