# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A predicted run's outcome is observed from its stages, not typed in (#1562)."""

from __future__ import annotations

import signal
import subprocess
from pathlib import Path

import pytest

from tests.infrastructure.gh.test_operation_estimate import Model, _services, repo  # noqa: F401
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.feasibility_prediction import FeasibilityPrediction
from vibey.infrastructure.gh.models.run_outcome import RunOutcome
from vibey.infrastructure.gh.repositories.prediction_ledger import PredictionLedger
from vibey.infrastructure.gh.services.prediction_grader import PredictionGrader
from vibey.infrastructure.gh.services.stage_runner import StageRunner

AT = "2026-12-27T00:00:00Z"
STAGES = ("install", "develop", "main")


class Jobs:
    """Exit codes by program name, standing in for the stage's real command."""

    def __init__(self, **codes: int) -> None:
        self.codes, self.ran = codes, []

    def __call__(self, command: list[str], **_: object) -> subprocess.CompletedProcess[bytes]:
        self.ran.append(command)
        return subprocess.CompletedProcess(command, self.codes.get(command[0], 0))


def _ledger(tmp_path: Path, verdict: str, blocked_at: str | None) -> Path:
    path = tmp_path / "predictions.jsonl"
    PredictionLedger().predict(
        FeasibilityPrediction("r1", "main", "install", STAGES, verdict, blocked_at, 0.5, AT), path
    )
    return path


def _grade(path: Path) -> str:
    ((prediction, outcome),) = PredictionLedger().pairs(path)
    return PredictionGrader().grade(prediction, outcome)


def test_a_job_predicted_infeasible_that_fails_at_the_named_stage_is_a_hit(tmp_path: Path) -> None:
    path = _ledger(tmp_path, "no", "develop")
    runner = StageRunner(run=Jobs(merge=3))

    assert runner.run("r1", "install", ["setup"], path) == 0
    assert _grade(path) == "pending"
    assert runner.run("r1", "develop", ["merge", "--token", "hunter2"], path) == 3

    ((_, outcome),) = PredictionLedger().pairs(path)
    assert outcome is not None and outcome.failed_at == "develop"
    assert outcome.source == "observed by vibey-gh run-stage: merge exited 3"
    assert _grade(path) == "hit"
    assert "hunter2" not in path.read_text()


def test_a_job_predicted_feasible_completes_only_when_every_stage_passed(tmp_path: Path) -> None:
    path = _ledger(tmp_path, "yes", None)
    runner = StageRunner(run=Jobs())

    for stage in STAGES[:-1]:
        runner.run("r1", stage, ["ok"], path)
        assert _grade(path) == "pending"
    runner.run("r1", "main", ["ok"], path)

    assert _grade(path) == "hit"


def test_a_failure_the_prediction_did_not_name_is_a_miss(tmp_path: Path) -> None:
    path = _ledger(tmp_path, "yes", None)

    StageRunner(run=Jobs(setup=1)).run("r1", "install", ["setup"], path)

    assert _grade(path) == "miss"


@pytest.mark.parametrize(
    ("run", "stage", "command", "message"),
    [
        ("r2", "install", ["ok"], "no prediction"),
        ("r1", "deploy", ["ok"], "not a stage of run"),
        ("r1", "develop", ["ok"], "before 'develop'"),
        ("r1", "install", [], "needs a command"),
    ],
)
def test_nothing_runs_when_the_observation_would_not_be_true(
    tmp_path: Path, run: str, stage: str, command: list[str], message: str
) -> None:
    path, jobs = _ledger(tmp_path, "yes", None), Jobs()

    with pytest.raises(ValueError, match=message):
        StageRunner(run=jobs).run(run, stage, command, path)

    assert jobs.ran == []


def test_a_recorded_stage_is_not_run_again(tmp_path: Path) -> None:
    path = _ledger(tmp_path, "yes", None)
    runner = StageRunner(run=Jobs())
    runner.run("r1", "install", ["ok"], path)

    with pytest.raises(ValueError, match="already recorded"):
        runner.run("r1", "install", ["ok"], path)


def test_a_settled_run_takes_no_more_stages(tmp_path: Path) -> None:
    path = _ledger(tmp_path, "yes", None)
    PredictionLedger().record_outcome(RunOutcome("r1", "install", "run 1", AT), path)

    with pytest.raises(ValueError, match="already has an outcome"):
        StageRunner(run=Jobs()).run("r1", "install", ["ok"], path)


@pytest.mark.parametrize("cancelled", [signal.SIGINT, signal.SIGTERM])
def test_a_cancelled_stage_is_not_evidence(tmp_path: Path, cancelled: signal.Signals) -> None:
    path = _ledger(tmp_path, "yes", None)

    assert StageRunner(run=Jobs(job=-cancelled)).run("r1", "install", ["job"], path) == (
        128 + cancelled
    )
    assert _grade(path) == "pending"
    assert PredictionLedger().observed_stages("r1", path) == ()


def test_a_stage_killed_by_any_other_signal_failed(tmp_path: Path) -> None:
    path = _ledger(tmp_path, "no", "install")

    code = StageRunner(run=Jobs(job=-signal.SIGKILL)).run("r1", "install", ["job"], path)

    assert code == 128 + signal.SIGKILL
    assert _grade(path) == "hit"


def test_the_command_runs_real_jobs_and_the_track_record_follows(repo, capsys) -> None:  # noqa: F811
    root, models, runner = repo
    models.model = Model(name="llama:405b", size_gb=229.0, context_length=8192)
    estimate = ["estimate", "--operation", "install", "--record-run", "r1"]
    assert Cli.main(estimate, services=_services(runner)) == 1
    other = [*estimate[:-1], "r0"]  # an earlier run in the same ledger is left alone
    assert Cli.main(other, services=_services(runner)) == 1
    capsys.readouterr()
    stage = ["run-stage", "--run", "r1", "--stage", "install", "--", "false"]

    assert Cli.main(stage) == 1

    out = capsys.readouterr().err
    assert "r1: hit" in out and "1 hit(s), 0 miss(es)" in out
    assert Cli.main(stage) == 2
    assert "already has an outcome" in capsys.readouterr().err


def test_a_stage_that_leaves_the_run_open_says_pending(repo, capsys) -> None:  # noqa: F811
    root, _, runner = repo
    Cli.main(
        ["estimate", "--operation", "develop", "--record-run", "r1"], services=_services(runner)
    )
    capsys.readouterr()

    assert Cli.main(["run-stage", "--run", "r1", "--stage", "install", "--", "true"]) == 0

    assert "awaiting an outcome" in capsys.readouterr().err


def test_a_command_that_cannot_start_records_nothing(repo, capsys) -> None:  # noqa: F811
    root, _, runner = repo
    Cli.main(
        ["estimate", "--operation", "install", "--record-run", "r1"], services=_services(runner)
    )
    capsys.readouterr()
    missing = str(root / "no-such-program")

    assert Cli.main(["run-stage", "--run", "r1", "--stage", "install", "--", missing]) == 2

    assert "vibey-gh run-stage:" in capsys.readouterr().err
    ledger = root / ".vibey" / "feasibility-predictions.jsonl"
    assert PredictionLedger().observed_stages("r1", ledger) == ()
