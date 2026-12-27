# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The graduated gate ladder is one declaration, and every trigger still matches its level.

`[gates]` in .vibey-gh.toml says what runs before a commit, before a push, and on a pull request
into a feature branch, into `develop` and into `main` (ADR-0120). These tests hold that table to
three promises:

* every level runs everything the level below it runs, and the top level still holds everything
  that ran at the full tier before the ladder existed (the pinned set below);
* every check points at something real: a pre-commit hook id, or a CI job and step;
* the hooks and ci.yml's `if:`s run each check at its level and not below it, with every doubt
  running more, never less -- a skipped required check passes on GitHub.

Checks are module-level functions: pytest collects functions (ADR-0016 permits it).
"""

import json
import os
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

from vibey.infrastructure.gh.services.gate_ladder_service import GateLadderService

from .test_ci_tiers_keep_every_row import ExpressionEvaluator

REPO = Path(__file__).resolve().parents[2]
WORKFLOWS = REPO / ".github" / "workflows"
CONFIG = tomllib.loads((REPO / ".vibey-gh.toml").read_text(encoding="utf-8"))
LADDER = GateLadderService.load(REPO / ".vibey-gh.toml")
LEVELS = [level.name for level in LADDER.ladder.levels]
LAYERS = (
    "domain",
    "application",
    "infrastructure",
    "cli",
    "capabilities",
    "jsonrpc",
    "mcp",
    "bootstrap",
)
# What a full-tier run held before the ladder (ci.yml, skip-markers, provenance, conventional
# commits and the local hooks). The ladder may add to it; it may never lose one of these.
FULL_TIER_BEFORE = {
    "ruff-check",
    "ruff-format",
    "secret-scan",
    "commit-message",
    "import-contract",
    "mypy",
    "mypy-other-trees",
    "provenance",
    "uv-lock",
    "workflow-audit",
    "npm-advisories",
    "typescript-artifacts",
    "corpus-index",
    "marketplace",
    "bandit",
    "pip-audit",
    "skip-markers",
    "noloss",
    "postgres-compatibility",
    "python-compatibility",
    "linux-platform",
    "docs",
    "container-image",
    "chart",
    "cluster-smoke",
    "full-suite",
    "layer-floors",
}


def _workflow(name: str) -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    return loaded


def _jobs() -> dict[str, Any]:
    jobs: dict[str, Any] = _workflow("ci.yml")["jobs"]
    return jobs


def _refs(check_id: str) -> list[tuple[str, str, str]]:
    """Each `ci` reference of a check as (workflow file, job, step name or '')."""
    refs = []
    for ref in LADDER.ladder.checks[check_id].ci:
        parts = ref.split(":", 2)
        refs.append((parts[0], parts[1], parts[2] if len(parts) == 3 else ""))
    return refs


def _expression(text: str) -> ExpressionEvaluator:
    return ExpressionEvaluator(text.strip().removeprefix("${{").removesuffix("}}").strip())


def _runs(job: str, step: str, level: str, *, narrow: bool) -> bool:
    """Whether ci.yml runs `job` (and `step`, when given) for a run at `level`."""
    spec = _jobs()[job]
    outputs = {
        "level": level,
        "narrow": "true" if narrow else "false",
        "full": "true",
        "areas": "[]",
        "postgres_any": "true",
    }
    needs = spec.get("needs", [])
    results = {name: "success" for name in ([needs] if isinstance(needs, str) else needs)}
    if "tests" in results and narrow:
        results["tests"] = "skipped"

    def holds(condition: object) -> bool:
        if condition is None:
            return True
        return _expression(str(condition)).evaluate(results, outputs, cancelled=False)

    if not holds(spec.get("if")):
        return False
    if not step:
        return True
    (found,) = [s for s in spec["steps"] if s.get("name") == step or s.get("run") == step]
    return holds(found.get("if"))


# ------------------------------------------------------------------------------- the table


def test_the_five_levels_in_order() -> None:
    assert LEVELS == ["commit", "push", "feature", "integration", "release"]


@pytest.mark.parametrize(("lower", "higher"), list(zip(LEVELS, LEVELS[1:], strict=False)))
def test_each_level_is_a_strict_superset_of_the_one_below(lower: str, higher: str) -> None:
    assert set(LADDER.check_ids(lower)) < set(LADDER.check_ids(higher))


def test_nothing_that_ran_at_the_full_tier_left_it() -> None:
    assert set(LADDER.check_ids("release")) >= FULL_TIER_BEFORE


def test_triggers_keep_their_levels() -> None:
    assert LADDER.ladder.triggers == {
        "pre-commit": "commit",
        "pre-push": "push",
        "pull-request-feature": "feature",
        "pull-request-integration": "integration",
        "pull-request-release": "release",
        "push": "release",
        "schedule": "release",
        "workflow_dispatch": "release",
        "merge_group": "release",
    }


# ------------------------------------------------------------------------------- the hooks


def _hooks() -> dict[str, dict[str, Any]]:
    loaded = yaml.safe_load((REPO / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    return {hook["id"]: hook for repo in loaded["repos"] for hook in repo["hooks"]}


def test_every_commit_level_check_has_a_commit_hook() -> None:
    hooks = _hooks()
    for check in LADDER.checks("commit"):
        assert check.precommit in hooks, check.id
        stages = hooks[check.precommit].get("stages", ["pre-commit"])
        assert set(stages) & {"pre-commit", "commit-msg"}, check.id


def test_the_pre_push_hook_runs_the_ladder_runner() -> None:
    hook = _hooks()["prepush-tier"]
    assert hook["stages"] == ["pre-push"] and hook["always_run"] is True
    assert hook["entry"].endswith("scripts/prepush_tier.py")


# ------------------------------------------------------------------------------- ci.yml


@pytest.mark.parametrize("check_id", sorted(set(LADDER.check_ids("release"))))
def test_every_ci_reference_names_a_real_job_and_step(check_id: str) -> None:
    for workflow, job, step in _refs(check_id):
        jobs = _workflow(workflow)["jobs"]
        assert job in jobs, f"{check_id}: {workflow} has no job {job!r}"
        if step:
            names = [s.get("name") or s.get("run") for s in jobs[job]["steps"]]
            assert step in names, f"{check_id}: {workflow}:{job} has no step {step!r}"


def _ci_checks(level: str) -> list[str]:
    return [c for c in LADDER.check_ids(level) if any(r[0] == "ci.yml" for r in _refs(c))]


@pytest.mark.parametrize("level", ["feature", "integration", "release"])
def test_a_pull_request_run_holds_every_check_of_its_level(level: str) -> None:
    narrow = level != "release"
    stood_for = {
        other
        for c in LADDER.checks(level)
        if not narrow or c.id != "full-suite"
        for other in c.stands_for
    }
    for check_id in _ci_checks(level):
        if narrow and check_id == "full-suite":
            continue
        if not narrow and check_id in stood_for:
            continue
        for _, job, step in [r for r in _refs(check_id) if r[0] == "ci.yml"]:
            assert _runs(job, step, level, narrow=narrow), f"{level}: {check_id} is skipped"


@pytest.mark.parametrize("level", ["feature", "integration"])
def test_a_run_does_not_hold_what_only_a_higher_level_does(level: str) -> None:
    higher = set(LADDER.check_ids("release")) - set(LADDER.check_ids(level))
    for check_id in sorted(higher):
        for workflow, job, step in _refs(check_id):
            if workflow == "ci.yml":
                assert not _runs(job, step, level, narrow=True), f"{level} runs {check_id}"


def test_a_narrowing_doubt_runs_the_whole_suite_and_the_floors_at_any_level() -> None:
    for level in ("feature", "integration"):
        assert _runs("tests", "Run test suite with coverage", level, narrow=False)
        assert _runs("gates", "Gate 4a - pytest domain layer (100% coverage)", level, narrow=False)


def test_every_pull_request_base_and_every_declared_event_starts_ci() -> None:
    # YAML reads the key `on` as True.
    on = _workflow("ci.yml")[True]
    assert not (on["pull_request"] or {}).get("branches"), "feature-branch PRs must run CI"
    for event in set(LADDER.ladder.triggers) - {"pre-commit", "pre-push"}:
        assert event.startswith("pull-request") or event in on, event


def test_the_floors_are_the_ci_gate_steps() -> None:
    check = LADDER.ladder.checks["layer-floors"]
    assert [argv[-2] for argv in check.local] == [
        f"--include=src/vibey/{layer}/*" for layer in LAYERS
    ]
    runs = {s.get("name"): s.get("run", "") for s in _jobs()["gates"]["steps"]}
    for layer, (_, _, step) in zip(LAYERS, _refs("layer-floors"), strict=True):
        assert f"src/vibey/{layer}/*" in runs[step] and "--fail-under=100" in runs[step]


def test_the_area_map_agrees_on_which_branch_is_the_release() -> None:
    areas = tomllib.loads((REPO / ".github" / "ci-areas.toml").read_text(encoding="utf-8"))
    assert areas["events"]["full_base_refs"] == [CONFIG["branches"]["release"]]


# --------------------------------------------------------------- the plan's level and shards


def _step(job: str, name: str) -> dict[str, Any]:
    (found,) = [s for s in _jobs()[job]["steps"] if s.get("name") == name]
    return found


def _specs(count: int) -> str:
    return json.dumps([f"{i}/{count}" for i in range(1, count + 1)], separators=(",", ":"))


def test_the_plan_defaults_to_the_top_level_and_every_shard() -> None:
    script = _jobs()["plan"]["steps"][0]["run"]
    for line in (
        "level=release",
        "narrow=false",
        f"test_shards={_specs(LADDER.ladder.test_shards)}",
        f"compat_shards={_specs(LADDER.ladder.compatibility_shards)}",
    ):
        assert line in script, line


@pytest.mark.parametrize(
    ("job", "output", "key", "count"),
    [
        ("tests", "test_shards", "shard", LADDER.ladder.test_shards),
        ("python-compatibility", "compat_shards", "shard", LADDER.ladder.compatibility_shards),
    ],
)
def test_the_shard_matrix_comes_from_the_plan_with_the_full_literal_behind_it(
    job: str, output: str, key: str, count: int
) -> None:
    matrix = _jobs()[job]["strategy"]["matrix"]
    want = f"${{{{ fromJSON(needs.plan.outputs.{output} || '{_specs(count)}') }}}}"
    assert matrix[key] == want
    assert _jobs()[job]["strategy"]["fail-fast"] is False


# ------------------------------------------------------- `gates` cannot report a run it lost


def _gates_verdict(narrow: str, tests: str, tmp_path: Path) -> int:
    script = _step("gates", "Require the test shards")["run"]
    env = {"PATH": os.environ["PATH"], "NARROW": narrow, "TESTS_RESULT": tests}
    return subprocess.run(
        ["bash", "-c", script], cwd=tmp_path, env=env, capture_output=True, check=False
    ).returncode


@pytest.mark.parametrize(
    ("narrow", "tests", "passes"),
    [
        ("true", "skipped", True),
        ("false", "success", True),
        ("", "success", True),
        ("false", "failure", False),
        ("false", "cancelled", False),
        ("false", "skipped", False),
        ("", "skipped", False),
        ("true", "failure", False),
    ],
)
def test_gates_fails_unless_the_shards_it_needs_succeeded(
    narrow: str, tests: str, passes: bool, tmp_path: Path
) -> None:
    assert (_gates_verdict(narrow, tests, tmp_path) == 0) is passes


def test_gates_runs_even_when_a_shard_fails_or_is_skipped() -> None:
    gates = _jobs()["gates"]
    assert {"plan", "lint", "tests"} <= set(gates["needs"])
    condition = _expression(gates["if"])
    for tests in ("success", "failure", "skipped", "cancelled"):
        results = {"uv-lock": "success", "lint": "success", "plan": "success", "tests": tests}
        assert condition.evaluate(results, {}, cancelled=False), tests


# ------------------------------------------- a lighter run cannot satisfy a protected branch


@pytest.mark.parametrize(("job", "check"), [("gates", "gates"), ("ci-result", "CI result")])
def test_a_feature_level_run_publishes_no_required_check_name(job: str, check: str) -> None:
    # Check runs belong to the commit, not the pull request: a green `gates` from a feature-branch
    # run would satisfy develop's ruleset after a retarget, or for a second pull request on the
    # same head. Under another name it is missing there, which blocks.
    spec = _jobs()[job]
    want = f"${{{{ needs.plan.outputs.level == 'feature' && '{check} (feature)' || '{check}' }}}}"
    assert spec["name"] == want
    assert "plan" in spec["needs"]
    assert check in CONFIG["rulesets"]["integration"]["required_checks"]
    for branch in ("integration", "release"):
        required = CONFIG["rulesets"][branch]["required_checks"]
        assert f"{check} (feature)" not in required


# ----------------------------------------------- the promotion's lines were already judged


@pytest.mark.parametrize(
    ("base", "head", "repo", "judges"),
    [
        ("main", "develop", "o/r", False),
        ("main", "fix/x", "o/r", True),
        ("main", "develop", "fork/r", True),
        ("develop", "feat/x", "o/r", True),
    ],
)
def test_diff_coverage_skips_only_this_repository_s_promotion(
    base: str, head: str, repo: str, judges: bool, tmp_path: Path
) -> None:
    stub = tmp_path / "uv"
    stub.write_text("#!/bin/sh\necho judged\n", encoding="utf-8")
    stub.chmod(0o755)
    step = _step("gates", "Diff coverage of the full run (T3)")
    assert set(step["env"]) == {"BASE_SHA", "BASE_REF", "HEAD_REF", "HEAD_REPO"}
    env = {
        "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
        "BASE_SHA": "abc",
        "BASE_REF": base,
        "HEAD_REF": head,
        "HEAD_REPO": repo,
        "GITHUB_REPOSITORY": "o/r",
    }
    done = subprocess.run(
        ["bash", "-c", step["run"]], env=env, capture_output=True, text=True, check=True
    )
    assert ("judged" in done.stdout.splitlines()) is judges


# ------------------------------------------------- one spelling of bandit, CI's, everywhere

GUIDANCE = (
    "CLAUDE.md",
    "AGENTS.md",
    "GEMINI.md",
    "CONTRIBUTING.md",
    "docs/agents/instructions.toml",
    "docs/reference/configuration.md",
    ".claude/skills/vibey-quality-gates/SKILL.md",
    ".agents/skills/vibey-quality-gates/SKILL.md",
    ".cursor/rules/vibey-quality-gates.mdc",
    ".agent/rules/vibey-quality-gates.md",
    ".claude/skills/claudeloop-quality-gates/SKILL.md",
    ".agents/skills/claudeloop-quality-gates/SKILL.md",
    ".cursor/rules/claudeloop-quality-gates.mdc",
    ".agent/rules/claudeloop-quality-gates.md",
)


def _bandit_as_ci_runs_it() -> list[str]:
    script = _step("gates", "Gate 6 - bandit")["run"].replace("\\\n", " ")
    return [" ".join(line.split()) for line in script.splitlines() if line.strip()]


def test_the_ladder_s_bandit_is_ci_s_bandit() -> None:
    local = [" ".join(argv) for argv in LADDER.ladder.checks["bandit"].local]
    assert [c.replace("uv run --extra dev ", "uv run ") for c in local] == _bandit_as_ci_runs_it()
    reproduce = CONFIG["branch_health"]["reproduce"]["gates :: Gate 6 - bandit"]
    assert reproduce == " && ".join(_bandit_as_ci_runs_it())


@pytest.mark.parametrize("path", GUIDANCE)
def test_no_guidance_gives_the_unscoped_bandit_that_fails_on_a_clean_tree(path: str) -> None:
    text = (REPO / path).read_text(encoding="utf-8")
    assert "bandit -q -r src/vibey" not in text
    for line in text.splitlines():
        if line.startswith(("uv run bandit", "bandit -q")):
            assert line in _bandit_as_ci_runs_it()
