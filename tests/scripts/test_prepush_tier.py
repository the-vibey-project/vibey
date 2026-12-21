# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""scripts/prepush_tier.py: what a push runs, and that it can never pass having run nothing."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from scripts import prepush_tier as pt
from scripts.interfaces.prepush_tier_interface import TierResult, TierRunnerInterface

Handler = Callable[[list[str]], TierResult]


class Scripted(TierRunnerInterface):
    """Answers git and `select` from a table, passes every other command, and remembers all."""

    def __init__(
        self,
        *,
        upstream: str | None = "origin/feature",
        existing: tuple[str, ...] = ("origin/feature", "origin/develop"),
        selection: dict[str, object] | None = None,
        fail: str | None = None,
    ) -> None:
        self.upstream = upstream
        self.existing = existing
        self.selection = selection
        self.fail = fail
        self.calls: list[list[str]] = []

    def run(self, argv: Sequence[str], *, capture: bool = False) -> TierResult:
        call = list(argv)
        self.calls.append(call)
        if call[:2] == ["git", "rev-parse"] and "@{upstream}" in call:
            return TierResult(0, self.upstream + "\n") if self.upstream else TierResult(128)
        if call[:2] == ["git", "rev-parse"]:
            return TierResult(0 if call[-1] in self.existing else 1)
        if "select" in call:
            if self.selection is None:
                return TierResult(1)
            return TierResult(
                0, "vibey-gh: test-impact: selected: x\n" + json.dumps(self.selection)
            )
        if self.fail and self.fail in " ".join(call):
            return TierResult(3)
        return TierResult(0)

    def commands(self) -> list[str]:
        return [" ".join(call) for call in self.calls]


def tier(tmp_path: Path, runner: Scripted, env: dict[str, str] | None = None) -> pt.PrePushTier:
    ticks = iter(range(0, 1000))
    return pt.PrePushTier(
        root=tmp_path, env=env or {}, runner=runner, clock=lambda: float(next(ticks))
    )


def selection(changed: list[str], *, full: bool = False, targets: int = 3) -> dict[str, object]:
    return {
        "full": full,
        "reasons": ["why"],
        "targets": [f"tests/t{n}.py" for n in range(targets)],
        "changed": changed,
    }


def test_the_base_is_the_upstream_when_there_is_one(tmp_path: Path) -> None:
    assert tier(tmp_path, Scripted()).base() == ("origin/feature", "")


def test_a_new_branch_is_measured_against_develop(tmp_path: Path) -> None:
    assert tier(tmp_path, Scripted(upstream=None)).base() == ("origin/develop", "")


def test_a_base_that_does_not_exist_says_so(tmp_path: Path) -> None:
    base, why = tier(tmp_path, Scripted(upstream=None, existing=())).base()
    assert base is None and "origin/develop" in why and "git fetch" in why


def test_a_missing_base_runs_the_full_tier_never_nothing(tmp_path: Path) -> None:
    runner = Scripted(upstream=None, existing=())
    assert tier(tmp_path, runner).run() == 0
    commands = runner.commands()
    assert any("--cov=vibey" in command for command in commands)
    assert any("bandit" in command for command in commands)


def test_select_reads_the_json_line_after_the_reasons(tmp_path: Path) -> None:
    chosen = selection(["src/vibey/domain/x.py"])
    assert tier(tmp_path, Scripted(selection=chosen)).select("origin/develop") == chosen


def test_an_unreadable_selection_is_none(tmp_path: Path) -> None:
    assert tier(tmp_path, Scripted(selection=None)).select("origin/develop") is None

    class Garbled(Scripted):
        def run(self, argv: Sequence[str], *, capture: bool = False) -> TierResult:
            if "select" in argv:
                return TierResult(0, "not json\n[1, 2]\n")
            return super().run(argv, capture=capture)

    assert tier(tmp_path, Garbled()).select("origin/develop") is None


def names(plan: list[tuple[str, list[str]]]) -> list[str]:
    return [name for name, _ in plan]


def test_a_domain_only_push_runs_the_import_linter_mypy_and_the_affected_tests(
    tmp_path: Path,
) -> None:
    plan = tier(tmp_path, Scripted()).steps(
        "origin/develop", selection(["src/vibey/domain/rotation.py"])
    )
    assert names(plan) == [
        "import-linter onion contract",
        "mypy --strict src/vibey",
        "affected tests and changed-line coverage",
    ]
    assert plan[-1][1][-4:] == ["cover-changed", "--base", "origin/develop", "--run-selection"]


def test_no_whole_layer_floor_bandit_or_pip_audit_in_the_push_tier(tmp_path: Path) -> None:
    plan = tier(tmp_path, Scripted()).steps("origin/develop", selection(["pyproject.toml"]))
    flat = " ".join(" ".join(argv) for _, argv in plan)
    for gone in ("bandit", "pip-audit", "coverage report", "--cov=vibey"):
        assert gone not in flat


def test_a_script_change_runs_the_other_declared_trees_not_mypy_of_vibey(tmp_path: Path) -> None:
    plan = tier(tmp_path, Scripted()).steps("origin/develop", selection(["scripts/a.py"]))
    assert names(plan) == [
        "import-linter onion contract",
        "mypy --strict on the other declared trees",
        "affected tests and changed-line coverage",
    ]


def test_a_doc_only_push_still_runs_the_selection(tmp_path: Path) -> None:
    plan = tier(tmp_path, Scripted()).steps("origin/develop", selection(["docs/x.md"]))
    assert names(plan) == [
        "import-linter onion contract",
        "affected tests and changed-line coverage",
    ]


def test_an_unreadable_selection_runs_every_static_gate(tmp_path: Path) -> None:
    plan = tier(tmp_path, Scripted()).steps("origin/develop", None)
    assert "mypy --strict src/vibey" in names(plan)
    assert "mypy --strict on the other declared trees" in names(plan)


def test_the_force_variable_runs_the_old_full_pre_push(tmp_path: Path) -> None:
    runner = Scripted()
    assert tier(tmp_path, runner, {pt.FORCE_ENV: "1"}).run() == 0
    flat = runner.commands()
    assert not any("select" in command for command in flat)
    for layer in pt.LAYERS:
        assert any(f"--include=src/vibey/{layer}/*" in command for command in flat)
    assert any("bandit" in command for command in flat)
    assert any("pip-audit" in command for command in flat)


@pytest.mark.parametrize("value", ["", "0", "false", "no", " "])
def test_a_false_force_value_is_not_force(tmp_path: Path, value: str) -> None:
    assert (
        tier(tmp_path, Scripted(), {pt.FORCE_ENV: value}).steps(
            "origin/develop", selection(["docs/x.md"])
        )[-1][0]
        == "affected tests and changed-line coverage"
    )


def test_the_first_failing_step_stops_the_push_and_names_the_escape(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = Scripted(selection=selection(["src/vibey/domain/x.py"]), fail="mypy")
    assert tier(tmp_path, runner).run() == 3
    err = capsys.readouterr().err
    assert "mypy --strict src/vibey FAILED" in err and "VIBEY_PREPUSH_FULL=1" in err
    assert not any("cover-changed" in command for command in runner.commands())


def test_a_signal_exit_is_still_a_failure(tmp_path: Path) -> None:
    class Killed(Scripted):
        def run(self, argv: Sequence[str], *, capture: bool = False) -> TierResult:
            if "lint-imports" in argv:
                return TierResult(-9)
            return super().run(argv, capture=capture)

    assert tier(tmp_path, Killed(selection=selection(["docs/x.md"]))).run() == 1


def test_a_full_selection_without_a_map_prints_the_build_command(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = Scripted(selection=selection(["src/vibey/domain/x.py"], full=True))
    assert tier(tmp_path, runner).run() == 0
    out = capsys.readouterr().out
    assert "FULL suite (why)" in out and pt.BUILD_COMMAND in out


def test_a_full_selection_with_a_map_names_the_reason_not_the_build(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / ".vibey").mkdir()
    (tmp_path / pt.MAP_PATH).write_text("{}", encoding="utf-8")
    runner = Scripted(selection=selection(["pyproject.toml"], full=True))
    assert tier(tmp_path, runner).run() == 0
    out = capsys.readouterr().out
    assert "FULL suite (why)" in out and pt.BUILD_COMMAND not in out


def test_a_narrow_selection_says_how_many_tests(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert tier(tmp_path, Scripted(selection=selection(["docs/x.md"], targets=7))).run() == 0
    assert "7 affected test files" in capsys.readouterr().out


def test_an_unreadable_selection_is_announced(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert tier(tmp_path, Scripted(selection=None)).run() == 0
    assert "the selection could not be read; the full suite runs" in capsys.readouterr().out


def test_the_default_runner_runs_a_real_command(tmp_path: Path) -> None:
    runner = pt.SubprocessTierRunner(tmp_path)
    assert runner.run(["python3", "-c", "print('hi')"], capture=True) == TierResult(0, "hi\n")
    assert runner.run(["python3", "-c", "raise SystemExit(4)"]).returncode == 4


def test_a_tenant_only_push_runs_that_tenants_own_suite_not_the_root_coverage_gate(
    tmp_path: Path,
) -> None:
    """The root coverage configuration measures `src/vibey` only, so `cover-changed` fails a
    push whose every changed file lives in a workspace tenant ("none of the changed files is
    measured"). A tenant keeps its own suite and its own 100% floor (ADR-0022): the push runs
    that, and only for the tenants it touched."""
    plan = tier(tmp_path, Scripted()).steps(
        "origin/develop",
        selection(["src/vibey/infrastructure/gh/pr_automation.py", "docs/gh/README.md"]),
    )
    assert names(plan) == [
        "import-linter onion contract",
        "mypy --strict on the other declared trees",
        "tenant src/vibey/infrastructure/gh: its own suite and coverage floor",
    ]
    argv = plan[-1][1]
    assert argv[argv.index("pytest") - 2 : argv.index("pytest") + 1] == ["python", "-m", "pytest"]
    assert argv[argv.index("--directory") + 1] == "src/vibey/infrastructure/gh"
    assert not any("cover-changed" in " ".join(a) for _, a in plan)


def test_each_touched_tenant_runs_once_in_a_stable_order(tmp_path: Path) -> None:
    plan = tier(tmp_path, Scripted()).steps(
        "origin/develop",
        selection(
            [
                "src/vibey/infrastructure/skills/a.md",
                "src/vibey/domain/claudeloop/claudeloop/x.py",
                "src/vibey/infrastructure/skills/b.md",
            ]
        ),
    )
    tenants = [n for n in names(plan) if n.startswith("tenant ")]
    assert tenants == [
        "tenant src/vibey/domain/claudeloop: its own suite and coverage floor",
        "tenant src/vibey/infrastructure/skills: its own suite and coverage floor",
    ]


def test_a_push_touching_a_tenant_and_the_root_runs_both(tmp_path: Path) -> None:
    plan = tier(tmp_path, Scripted()).steps(
        "origin/develop",
        selection(["src/vibey/cli/gh/cli.py", "src/vibey/domain/x.py"]),
    )
    assert "tenant src/vibey/infrastructure/gh: its own suite and coverage floor" in names(plan)
    assert "affected tests and changed-line coverage" in names(plan)


def test_a_file_directly_under_a_tenants_parent_is_not_a_tenant(tmp_path: Path) -> None:
    plan = tier(tmp_path, Scripted()).steps(
        "origin/develop", selection(["src/vibey_tools/README.md"])
    )
    assert not any(n.startswith("tenant ") for n in names(plan))
    assert "affected tests and changed-line coverage" in names(plan)
