# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The root suites in CI run through the family's own test harness, always fresh (#736).

10.e says the family is used in CI, and on a self-hosted forge whose runners share a machine the
harness's lock is what keeps 8.e. A verifier produces its own evidence, so every request is
`--fresh`. The checks are module-level functions: pytest collects functions (ADR-0016 permits it).
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
JOBS: dict[str, Any] = yaml.safe_load((REPO / ".github" / "workflows" / "ci.yml").read_text())[
    "jobs"
]

ROUTED = ("tests", "noloss", "postgres-compatibility")
REQUEST = "uv run vibey test run --backend local --fresh --full-output --"
STATE_DIR = 'echo "VIBEY_HARNESS_STATE_DIR=$RUNNER_TEMP/vibey-test-harness" >> "$GITHUB_ENV"'
# Jobs that run the suite directly, each a machine of its own, named so that a new one cannot
# join them silently. The Arch Linux and macOS shards (#2644, #2650) are listed ahead of the
# merge that brings them in.
NOT_ROUTED = {"python-compatibility", "linux-platform", "tests-arch", "tests-macos"}


def _scripts(job: str) -> list[str]:
    return [" ".join(step["run"].split()) for step in JOBS[job]["steps"] if "run" in step]


def _requests(job: str) -> list[str]:
    return [script for script in _scripts(job) if script.startswith(REQUEST)]


@pytest.mark.parametrize("job", ROUTED)
def test_root_suites_run_through_the_harness_fresh(job: str) -> None:
    assert len(_requests(job)) == 1


def test_no_other_job_runs_the_suite_past_the_harness() -> None:
    direct = {
        job
        for job in JOBS
        for script in _scripts(job)
        if "pytest" in script.split() and not script.startswith(REQUEST)
    }

    assert direct <= NOT_ROUTED


@pytest.mark.parametrize("job", ROUTED)
def test_each_root_job_keeps_its_state_dir_private(job: str) -> None:
    """`runner.temp` is not readable from a job-level `env`, so a step exports it before the
    suite is requested."""
    scripts = _scripts(job)

    assert scripts.index(STATE_DIR) < scripts.index(_requests(job)[0])


@pytest.mark.parametrize("job", ROUTED)
def test_each_root_job_shows_dead_letters_on_failure(job: str) -> None:
    last = JOBS[job]["steps"][-1]

    assert last["run"] == "uv run vibey test dead-letters"
    assert last["if"] == "failure()"


def test_a_shard_names_its_coverage_after_the_harness_restores_it() -> None:
    """The harness records into a private file and restores it as `.coverage`."""
    (request,) = _requests("tests")

    assert request.endswith('$COVERAGE_CONTEXT mv .coverage "$COVERAGE_FILE"')


@pytest.mark.parametrize(
    ("job", "name"),
    [
        ("tests", "Test shard ${{ matrix.shard }}"),
        ("noloss", "No-loss property suite (10,000 examples)"),
        ("postgres-compatibility", "PostgreSQL ${{ matrix.postgres }} compatibility"),
    ],
)
def test_no_job_is_renamed(job: str, name: str) -> None:
    assert JOBS[job]["name"] == name
