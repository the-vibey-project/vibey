# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every publish is followed by the superseded-release report (Constitution V.4, #703).

`vibey-gh report-superseded` names what a publish superseded. When the published range
ratified a governance change, Article V.4 makes the yank the maintainer's immediate next
act, so the job opens a checklist issue. Reporting happens after the publish, so it may
show red but never fails the release.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
JOBS = [
    ("superseded-testpypi", "testpypi", "refs/heads/develop", "TestPyPI"),
    ("superseded-pypi", "pypi", "refs/heads/main", "PyPI"),
]
NAMED = "Constitution V.4: a publish must report what it superseded"


def _jobs() -> dict[str, Any]:
    text = (REPO / ".github" / "workflows" / "vibey-engine.yml").read_text(encoding="utf-8")
    return yaml.safe_load(text)["jobs"]


def _step(job: dict[str, Any], needle: str) -> dict[str, Any]:
    (step,) = [s for s in job["steps"] if needle in s.get("run", "")]
    return step


@pytest.mark.parametrize(("name", "index", "ref", "label"), JOBS)
def test_each_publish_is_followed_by_a_superseded_report(
    name: str, index: str, ref: str, label: str
) -> None:
    jobs = _jobs()
    assert name in jobs, NAMED
    job = jobs[name]

    assert job["needs"] == ["build", index], NAMED
    assert job["if"] == f"github.ref == '{ref}'", NAMED
    assert job["permissions"] == {"contents": "read", "issues": "write"}, NAMED
    # The publish already happened: a failed report must not fail `Release`, whose success
    # is what the tag, the GitHub Release and the documentation follow.
    assert job["continue-on-error"] is True
    assert job["steps"][0]["with"]["fetch-depth"] == 0, NAMED
    run = _step(job, "report-superseded")["run"]
    assert f"--index {index} --project vibey-engine" in run, NAMED
    assert '--governance-since "${BEFORE}"' in run, NAMED
    assert "--checklist-out yank.md" in run, NAMED


@pytest.mark.parametrize(("name", "index", "ref", "label"), JOBS)
def test_a_ratifying_range_opens_the_yank_checklist_issue(
    name: str, index: str, ref: str, label: str
) -> None:
    step = _step(_jobs()[name], "gh issue create")

    assert "[ -s yank.md ] && grep -q 'Article V.4' yank.md" in step["run"], NAMED
    assert step["env"]["INDEX_LABEL"] == label
    # A replayed job finds its issue instead of opening a second one.
    assert "gh issue list" in step["run"]


@pytest.mark.parametrize(("name", "index", "ref", "label"), JOBS)
def test_the_new_run_blocks_are_valid_bash(name: str, index: str, ref: str, label: str) -> None:
    for step in _jobs()[name]["steps"]:
        if "run" in step:
            done = subprocess.run(
                ["bash", "-n"], input=step["run"], capture_output=True, text=True, check=False
            )
            assert done.returncode == 0, done.stderr
