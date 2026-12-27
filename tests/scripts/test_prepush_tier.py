# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""scripts/prepush_tier.py: what a push runs, and that it can never pass having run nothing."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from scripts import prepush_tier as pt
from scripts.interfaces.prepush_tier_interface import (
    TierResult,
    TierRunnerInterface,
    TierStep,
)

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


def names(plan: Sequence[TierStep]) -> list[str]:
    return [step.name for step in plan]


# The push level holds the commit level again, so these three run on every push.
ALWAYS = ["ruff-check", "ruff-format", "secret-scan"]


def test_a_domain_only_push_runs_the_import_linter_mypy_and_the_affected_tests(
    tmp_path: Path,
) -> None:
    plan = tier(tmp_path, Scripted()).steps(
        "origin/develop", selection(["src/vibey/domain/rotation.py"])
    )
    assert names(plan) == [*ALWAYS, "import-contract", "mypy", "affected-tests"]
    assert plan[-1].argv[-4:] == ("cover-changed", "--base", "origin/develop", "--run-selection")
    assert {step.wave for step in plan} == {0}, "nothing waits: the checks run beside the tests"


def test_no_whole_layer_floor_bandit_or_pip_audit_in_the_push_level(tmp_path: Path) -> None:
    plan = tier(tmp_path, Scripted()).steps("origin/develop", selection(["pyproject.toml"]))
    flat = " ".join(" ".join(step.argv) for step in plan)
    for gone in ("bandit", "pip-audit", "coverage report", "--cov=vibey"):
        assert gone not in flat


def test_a_script_change_runs_the_other_declared_trees_not_mypy_of_vibey(tmp_path: Path) -> None:
    plan = tier(tmp_path, Scripted()).steps("origin/develop", selection(["scripts/a.py"]))
    assert names(plan) == [*ALWAYS, "import-contract", "mypy-other-trees", "affected-tests"]


def test_a_doc_only_push_still_runs_the_selection(tmp_path: Path) -> None:
    plan = tier(tmp_path, Scripted()).steps("origin/develop", selection(["docs/x.md"]))
    assert names(plan) == [*ALWAYS, "import-contract", "affected-tests"]


def test_an_unreadable_selection_runs_every_static_gate(tmp_path: Path) -> None:
    plan = tier(tmp_path, Scripted()).steps("origin/develop", None)
    assert {"mypy", "mypy-other-trees"} <= set(names(plan))


def test_the_force_variable_runs_the_release_level_with_all_eight_floors(tmp_path: Path) -> None:
    runner = Scripted()
    assert tier(tmp_path, runner, {pt.FORCE_ENV: "1"}).run() == 0
    flat = runner.commands()
    assert not any("select" in command for command in flat)
    for layer in (
        "domain",
        "application",
        "infrastructure",
        "cli",
        "capabilities",
        "jsonrpc",
        "mcp",
        "bootstrap",
    ):
        assert any(f"--include=src/vibey/{layer}/*" in command for command in flat)
    assert any("bandit" in command for command in flat)
    assert any("pip-audit" in command for command in flat)
    assert any("--cov=vibey" in command for command in flat)
    assert not any("--run-selection" in command for command in flat), "the full suite covers it"
    assert any("--data .coverage" in command for command in flat)


def test_the_floors_wait_for_the_suite_that_feeds_them(tmp_path: Path) -> None:
    plan = tier(tmp_path, Scripted(), {pt.FORCE_ENV: "1"}).steps("origin/develop", None)
    wave = {step.name: step.wave for step in plan}
    assert wave["full-suite"] == 0
    assert wave["layer-floors (1/8)"] == 1
    assert wave["diff-coverage-full-run"] == 1


def test_a_missing_base_skips_only_the_checks_that_diff_against_it(tmp_path: Path) -> None:
    plan = tier(tmp_path, Scripted()).steps(None, None)
    assert "full-suite" in names(plan)
    assert "diff-coverage-full-run" not in names(plan)


@pytest.mark.parametrize("value", ["", "0", "false", "no", " "])
def test_a_false_force_value_is_not_force(tmp_path: Path, value: str) -> None:
    assert (
        tier(tmp_path, Scripted(), {pt.FORCE_ENV: value})
        .steps("origin/develop", selection(["docs/x.md"]))[-1]
        .name
        == "affected-tests"
    )


def test_every_failure_of_a_wave_is_reported_with_the_escape(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    class Two(Scripted):
        def run(self, argv: Sequence[str], *, capture: bool = False) -> TierResult:
            if "mypy" in argv:
                return TierResult(3, "a type error")
            if "lint-imports" in argv:
                return TierResult(2, "a broken contract")
            return super().run(argv, capture=capture)

    runner = Two(selection=selection(["src/vibey/domain/x.py"]))
    assert tier(tmp_path, runner).run() == 2
    captured = capsys.readouterr()
    assert "mypy FAILED" in captured.err and "import-contract FAILED" in captured.err
    assert "VIBEY_PREPUSH_FULL=1" in captured.err
    assert "a type error" in captured.out and "a broken contract" in captured.out


def test_a_failed_wave_stops_the_ones_that_wait_for_it(tmp_path: Path) -> None:
    runner = Scripted(fail="--cov=vibey")
    assert tier(tmp_path, runner, {pt.FORCE_ENV: "1"}).run() == 3
    assert not any("coverage report" in command for command in runner.commands())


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


def test_a_push_inside_a_former_tenant_context_is_gated_like_any_other_source(
    tmp_path: Path,
) -> None:
    """There is one package and one coverage configuration (ADR-0115): a change under a context
    that used to be a workspace tenant (`src/vibey/infrastructure/gh`, `.../claudeloop`) is measured
    by the root `cover-changed` step, and no per-tenant suite step exists beside it."""
    plan = tier(tmp_path, Scripted()).steps(
        "origin/develop",
        selection(
            [
                "src/vibey/infrastructure/gh/pr_automation.py",
                "src/vibey/infrastructure/claudeloop/x.py",
                "docs/gh/README.md",
            ]
        ),
    )
    assert names(plan) == [*ALWAYS, "import-contract", "mypy", "affected-tests"]
    assert not any(n.startswith("tenant ") for n in names(plan))
