# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`scripts/runner_shortage.py` against a fake forge.

The cases are the runs of 2026-12-28 and 29: macOS jobs no runner ever picked up, the gate jobs
that failed because of them, and a develop run that also held a real compile error.

Module-level test functions rather than a class with an interface beside it (ADR-0016):
pytest collects `test_*` functions, and the rule is about production code.
"""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from scripts import runner_shortage as rs

NOW = datetime(2026, 12, 29, 16, 0, tzinfo=UTC)
NOTE = "The job was not acquired by Runner of type hosted even after multiple attempts"
SETTINGS: dict[str, Any] = {
    "workflow": "ci.yml",
    "branches": ["main"],
    "events": ["push", "schedule"],
    "window_hours": 72,
    "annotation": "was not acquired by Runner",
    "consequence_steps": ["Require the test shards"],
    "max_attempts": 3,
    "settled_hours": 3,
}


def run(rid: int, conclusion: str | None = "failure", **extra: Any) -> dict[str, Any]:
    return {
        "id": rid,
        "path": ".github/workflows/ci.yml",
        "event": "push",
        "status": "completed" if conclusion else "in_progress",
        "conclusion": conclusion,
        "run_attempt": 1,
        "created_at": "2026-12-29T13:00:00Z",
        "updated_at": "2026-12-29T15:00:00Z",
        "html_url": f"https://example/{rid}",
        **extra,
    }


def job(jid: int, name: str, conclusion: str, step: str = "", runner: str = "") -> dict[str, Any]:
    steps = [{"name": "Set up job", "conclusion": "success"}]
    if step:
        steps.append({"name": step, "conclusion": "failure"})
    return {
        "id": jid,
        "name": name,
        "conclusion": conclusion,
        "runner_name": runner,
        "steps": steps,
    }


LOST = job(1, "Test shard 1/4 (macOS)", "cancelled")
GATE = job(2, "gates (macOS)", "failure", step="Require the test shards")
GREEN = job(3, "gates", "success")


class FakeForge:
    def __init__(
        self,
        runs: list[dict[str, Any]],
        jobs: list[dict[str, Any]] | None = None,
        notes: dict[int, list[str]] | None = None,
        refuse: bool = False,
    ) -> None:
        self._runs = runs
        self._jobs = jobs or []
        self._notes = {1: [NOTE]} if notes is None else notes
        self._refuse = refuse
        self.since: datetime | None = None
        self.reran: list[int] = []

    def runs(self, branch: str, since: datetime) -> list[dict[str, Any]]:
        self.since = since
        return self._runs

    def jobs(self, run_id: int) -> list[dict[str, Any]]:
        return self._jobs

    def annotations(self, job_id: int) -> list[str]:
        return self._notes.get(job_id, [])

    def rerun_failed(self, run_id: int) -> bool:
        if not self._refuse:
            self.reran.append(run_id)
        return not self._refuse


def rescue(forge: FakeForge) -> list[tuple[str, str]]:
    found = rs.RunnerShortage(forge, SETTINGS).rescue(NOW)
    return [(f["action"], f["why"]) for f in found]


def test_a_run_red_only_for_want_of_a_runner_is_rerun() -> None:
    forge = FakeForge([run(7)], [LOST, GATE, GREEN])
    assert rescue(forge) == [("re-run", "no runner for Test shard 1/4 (macOS)")]
    assert forge.reran == [7]
    assert forge.since == datetime(2026, 12, 26, 16, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    "real",
    [
        job(9, "Rust client", "failure", step="Compile the generator"),
        job(9, "Rust client", "failure"),  # red with no failed step named: not explained
        job(9, "Rust client", "timed_out", runner="GitHub Actions 4"),
        job(9, "Rust client", "cancelled", runner="GitHub Actions 4"),  # it had a runner
        job(9, "Rust client", "cancelled"),  # nobody says why: a person may have cancelled it
    ],
)
def test_one_real_failure_leaves_the_whole_run_alone(real: dict[str, Any]) -> None:
    forge = FakeForge([run(7)], [LOST, GATE, real])
    assert rescue(forge) == [("none", "Rust client really failed")]
    assert forge.reran == []


def test_a_gate_that_failed_with_no_lost_job_is_not_a_shortage() -> None:
    forge = FakeForge([run(7)], [GATE, GREEN])
    assert rescue(forge) == [("none", "no job was left without a runner")]
    assert forge.reran == []


def test_the_attempts_are_bounded_and_a_refusal_is_reported() -> None:
    last = FakeForge([run(7, run_attempt=3)], [LOST])
    assert rescue(last)[0][1].endswith("attempt limit reached")
    assert last.reran == []
    assert rescue(FakeForge([run(7)], [LOST], refuse=True))[0][0] == "refused"


def test_only_the_newest_run_of_each_event_is_judged() -> None:
    forge = FakeForge(
        [
            run(1, created_at="2026-12-28T01:00:00Z"),
            run(2, None, created_at="2026-12-29T01:00:00Z"),
            run(3, "success", event="schedule"),
            run(4, event="workflow_dispatch"),
            run(5, path=".github/workflows/changelog.yml"),
        ],
        [LOST],
    )
    assert rescue(forge) == [("none", "still running"), ("none", "green")]
    assert forge.reran == []


@pytest.mark.parametrize(
    ("extra", "action"),
    [
        ({"run_attempt": 2}, "settled"),
        ({"run_attempt": 1}, "none"),  # branch-health.yml judged it by itself
        ({"run_attempt": 2, "updated_at": "2026-12-29T09:00:00Z"}, "none"),
        ({"run_attempt": 2, "event": "schedule"}, "none"),
    ],
)
def test_a_recent_green_rerun_of_a_push_is_handed_on(extra: dict[str, Any], action: str) -> None:
    assert rescue(FakeForge([run(7, "success", **extra)])) == [(action, "green")]


def test_the_command_writes_the_settled_runs_and_fails_on_a_refusal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "settled"
    now = datetime.now(UTC).isoformat()
    green = FakeForge([run(7, "success", run_attempt=2, updated_at=now)])
    assert rs.main([str(out)], green) == 0
    assert set(out.read_text().split()) == {"7"}
    assert "| settled | green |" in capsys.readouterr().out
    assert rs.main([str(out)], FakeForge([run(7)], [LOST], refuse=True)) == 1
    assert out.read_text() == ""
    assert rs.main([], green) == 2


def test_no_run_in_the_window_is_said_out_loud() -> None:
    assert "No run of a watched branch" in rs.table([])


def test_the_forge_reads_jobs_and_annotations_and_raises_when_it_cannot() -> None:
    answers = {"jobs": [LOST], "annotations": [{"message": NOTE}]}
    code = 0

    def fake(argv: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        kind = argv[2].partition("?")[0].rsplit("/", 1)[1]
        lines = "\n".join(json.dumps(item) for item in answers[kind])
        return subprocess.CompletedProcess(argv, code, lines + "\n", "")

    forge = rs.GhShortageForge(fake)
    assert forge.jobs(7) == [LOST]
    assert forge.annotations(1) == [NOTE]
    code = 1
    with pytest.raises(subprocess.CalledProcessError):
        forge.jobs(7)


def test_every_declared_consequence_step_is_a_step_of_the_workflow() -> None:
    """A renamed step would silently turn every consequence into a real failure."""
    settings = rs.tomllib.loads((rs.REPO / rs.CONFIG).read_text(encoding="utf-8"))[
        "runner_shortage"
    ]
    ci = (rs.REPO / ".github/workflows" / settings["workflow"]).read_text(encoding="utf-8")
    for step in settings["consequence_steps"]:
        assert f"- name: {step}\n" in ci, step
