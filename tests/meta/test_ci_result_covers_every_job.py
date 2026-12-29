# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`ci-result` is the one check that is red when any CI job is red.

Only a handful of CI checks are required on develop, so a job outside that set can fail
and still merge. `ci-result` depends on every job and fails unless each one finished
`success` or `skipped`, so a single required check can stand for the whole workflow.

`needs` is derived from the live job list rather than enumerated here: a hard-coded list
is the same defect one layer up (ADR-0018). The step's script is executed, not just
grepped, because a gate that reports success it did not observe is a liability.
"""

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
JOB = "ci-result"
# The one job `ci-result` cannot need, because it needs `ci-result`: the nightly's report
# (SP1-B Task 4). It runs after a scheduled run only, so it is never a check on a pull
# request, a push or the merge queue.
AFTER_CI_RESULT = {"nightly-report"}


def _jobs() -> dict[str, Any]:
    workflow = yaml.safe_load((REPO / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
    jobs: dict[str, Any] = workflow["jobs"]
    return jobs


def _step() -> dict[str, Any]:
    steps = _jobs()[JOB]["steps"]
    assert len(steps) == 1, f"{JOB} must have exactly one step, found {len(steps)}"
    step: dict[str, Any] = steps[0]
    return step


def _needs_json(results: dict[str, str]) -> str:
    return json.dumps({job: {"result": result, "outputs": {}} for job, result in results.items()})


def _run(needs_json: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    env = {"PATH": os.environ["PATH"], "NEEDS_JSON": needs_json}
    return subprocess.run(
        ["bash", "-c", _step()["run"]],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_ci_result_needs_every_other_job() -> None:
    # A pytest function is the collection contract, so ADR-0016 permits it here.
    jobs = _jobs()
    assert JOB in jobs, f"ci.yml has no `{JOB}` job"
    expected = set(jobs) - {JOB} - AFTER_CI_RESULT
    actual = set(jobs[JOB]["needs"])
    assert actual == expected, (
        f"{JOB} must need every other job. Missing from needs: {sorted(expected - actual)}; "
        f"needs a job that does not exist: {sorted(actual - expected)}"
    )


def test_the_only_job_ci_result_does_not_need_comes_after_it_and_only_on_a_schedule() -> None:
    jobs = _jobs()
    assert set(jobs) >= AFTER_CI_RESULT
    for job in AFTER_CI_RESULT:
        assert JOB in jobs[job]["needs"], f"{job} must come after {JOB}"
        assert "github.event_name == 'schedule'" in str(jobs[job]["if"]), job


def test_a_skipped_nightly_reads_as_green(tmp_path: Path) -> None:
    # A nightly whose tip is the last green one's runs uv-lock and plan and skips the rest:
    # that must not read as red.
    results = {job: "skipped" for job in _jobs()[JOB]["needs"]}
    results.update({"uv-lock": "success", "plan": "success"})
    done = _run(_needs_json(results), tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr


def test_ci_result_runs_even_when_a_needed_job_fails() -> None:
    assert _jobs()[JOB]["if"] == "always()"


def test_ci_result_step_fails_on_failure_and_cancellation_but_not_skip(tmp_path: Path) -> None:
    ok = _run(_needs_json({"a": "success", "b": "skipped"}), tmp_path)
    assert ok.returncode == 0, ok.stdout + ok.stderr
    assert "a" in ok.stdout and "b" in ok.stdout

    for results in ({"a": "failure"}, {"a": "cancelled"}, {"a": "success", "b": "weird"}):
        bad = _run(_needs_json(results), tmp_path)
        assert bad.returncode == 1, f"{results} must fail: {bad.stdout}{bad.stderr}"

    for empty in ("", "{}"):
        nothing = _run(empty, tmp_path)
        assert nothing.returncode == 1, f"{empty!r} must fail: nothing ran"


def test_no_workflow_expression_is_interpolated_into_the_script() -> None:
    assert "${{" not in _step()["run"]
    assert _step()["env"]["NEEDS_JSON"] == "${{ toJSON(needs) }}"


# --- `lint`: the cheap static gates run first, so a lint failure stops the fan-out ---------

LINT = "lint"
# Every job that runs Python or the container waits for `lint`. The JS jobs have
# their own typecheck and gain nothing from waiting on Python lint, and `chart` is a Helm
# render; they stay ungated so they keep running in parallel.
GATED_BY_LINT = {
    "tests",
    "gates",
    "noloss",
    "postgres-compatibility",
    "python-compatibility",
    "linux-platform",
    "docs",
    "image",
    "image-arm64",
    "cluster-smoke",
    "installer-smoke-arch",
    "installer-smoke-macos",
    "arch-install",
    "client-typescript",
    "client-typescript-clean-machine",
    "client-rust",
    "client-rust-clean-machine",
    "client-c",
    "tests-arch",
    "gates-arch",
    "tests-macos",
    "gates-macos",
}
# The default-OS sweeps (8.h) run the same gates on another system, which is their point;
# tests/meta/test_ci_default_os.py holds them to the Ubuntu ones.
OS_SWEEPS = {"tests-arch", "gates-arch", "tests-macos", "gates-macos"}
# `plan` is neither: it has no `needs` at all (it must never wait on, or be cut by, another
# job) and it gates nothing itself: the jobs read its outputs (SP1-B). tests/meta/test_ci_plan_job.py
# pins its shape and tests/meta/test_ci_tiers_keep_every_row.py what reads it.
REPORT_ONLY = {"plan"}
UNGATED_BY_LINT = {
    "chart",
}
# Moved verbatim from `gates` into `lint`, in this order.
MOVED_STEPS = [
    "Install uv",
    "Set up Python",
    "Install dependencies",
    "Install the TypeScript compiler",
    "Gate 0a - committed JavaScript is generated from TypeScript",
    "Gate 0 - governance corpus index",
    "Gate 1 - ruff check",
    "Gate 2 - ruff format --check",
    "Gate 3 - mypy --strict",
    "Gate 5 - lint-imports (onion contract)",
]
# Moved gates only: setup is duplicated on purpose, a gate must run exactly once.
MOVED_GATES = MOVED_STEPS[4:]
STAYING_GATES = [
    "Gate 4a - pytest domain layer (100% coverage)",
    "Gate 4b - pytest application layer (100% coverage)",
    "Gate 4c - pytest infrastructure layer (100% coverage)",
    "Gate 4d - pytest CLI layer (100% coverage)",
    "Gate 6 - bandit",
    "Gate 7 - pip-audit",
]


def _step_names(job: str) -> list[str]:
    return [str(step.get("name", "")) for step in _jobs()[job]["steps"]]


def _needs(job: str) -> set[str]:
    needs = _jobs()[job].get("needs", [])
    return {needs} if isinstance(needs, str) else set(needs)


def test_lint_job_exists_after_uv_lock_with_its_declared_name() -> None:
    jobs = _jobs()
    assert LINT in jobs, "ci.yml has no `lint` job"
    assert jobs[LINT]["name"] == "Lint and static gates"
    # `plan` is read for the nightly's skip alone (tests/meta/test_ci_nightly.py).
    assert _needs(LINT) == {"uv-lock", "plan"}


def test_exactly_the_python_and_container_jobs_wait_for_lint() -> None:
    jobs = _jobs()
    waiting = {job for job in jobs if LINT in _needs(job)} - {"ci-result"}
    assert waiting == GATED_BY_LINT, (
        f"jobs gated by lint: {sorted(waiting)}; expected {sorted(GATED_BY_LINT)}"
    )
    assert set(jobs) - {LINT, "ci-result", "uv-lock"} - REPORT_ONLY - AFTER_CI_RESULT == (
        GATED_BY_LINT | UNGATED_BY_LINT
    )


def test_jobs_that_waited_for_uv_lock_still_do() -> None:
    for job in (
        "tests",
        "gates",
        "noloss",
        "postgres-compatibility",
        "python-compatibility",
        "linux-platform",
    ):
        assert {"uv-lock", LINT} <= _needs(job), job


def test_moved_steps_live_in_lint_in_order_and_gates_are_not_duplicated() -> None:
    names = _step_names(LINT)
    assert [n for n in names if n in MOVED_STEPS] == MOVED_STEPS
    gates_names = _step_names("gates")
    assert not set(MOVED_GATES) & set(gates_names), "a moved gate is still in `gates`"
    every_gate = [
        n for job in set(_jobs()) - OS_SWEEPS for n in _step_names(job) if n.startswith("Gate ")
    ]
    assert len(every_gate) == len(set(every_gate)), "a gate runs in more than one job"


def test_gates_keeps_the_test_suite_and_the_remaining_gates() -> None:
    names = _step_names("gates")
    for step in STAYING_GATES:
        assert step in names, f"`gates` lost {step!r}"
        assert step not in _step_names(LINT)


def test_gates_keeps_the_environment_the_test_suite_needs() -> None:
    names = _step_names("gates")
    for setup in ("Install uv", "Set up Python", "Install dependencies"):
        assert setup in names
    # The suite recompiles the TypeScript artifacts (tests/meta/test_typescript_artifacts.py),
    # so `gates` still needs Node and the compiler even though Gate 0a moved out.
    assert "Install the TypeScript compiler" in names


def test_the_suite_runs_in_the_shards_alone() -> None:
    suite = "Run test suite with coverage"
    assert [job for job in _jobs() if suite in _step_names(job)] == [
        "tests",
        "tests-arch",
        "tests-macos",
    ]
    for setup in ("Install uv", "Set up Python", "Install dependencies"):
        assert setup in _step_names("tests")
    assert "Install the TypeScript compiler" in _step_names("tests")


def test_ci_result_needs_lint() -> None:
    assert LINT in _needs("ci-result")
