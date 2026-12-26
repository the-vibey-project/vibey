# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Feasibility predictions are recorded, graded against what a run did, and published (#1562)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.infrastructure.gh.test_delivery_cli import _scripted_forecast_gh
from tests.infrastructure.gh.test_operation_estimate import Model, _services, repo  # noqa: F401
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.estimate_config import EstimateConfig
from vibey.infrastructure.gh.models.feasibility_prediction import FeasibilityPrediction
from vibey.infrastructure.gh.models.run_outcome import RunOutcome
from vibey.infrastructure.gh.repositories.prediction_ledger import PredictionLedger
from vibey.infrastructure.gh.services.prediction_grader import PredictionGrader

AT = "2026-12-26T00:00:00Z"


def _prediction(run: str = "r1", verdict: str = "no", blocked_at: str | None = "develop"):
    return FeasibilityPrediction(
        run, "main", "install", ("install", "develop", "main"), verdict, blocked_at, 0.5, AT
    )


def _outcome(run: str = "r1", failed_at: str | None = "develop") -> RunOutcome:
    return RunOutcome(run, failed_at, "https://ci.example/runs/1", AT)


@pytest.mark.parametrize(
    ("verdict", "blocked_at", "failed_at", "grade"),
    [
        ("no", "develop", "develop", "hit"),
        ("no", "develop", "install", "miss"),
        ("no", "develop", None, "miss"),
        ("yes", None, None, "hit"),
        ("yes", None, "main", "miss"),
        ("unknown", None, None, "ungraded"),
    ],
)
def test_a_prediction_is_graded_against_what_the_run_did(
    verdict: str, blocked_at: str | None, failed_at: str | None, grade: str
) -> None:
    prediction = _prediction(verdict=verdict, blocked_at=blocked_at)

    assert PredictionGrader().grade(prediction, _outcome(failed_at=failed_at)) == grade


def test_no_outcome_is_pending_and_unknown_is_never_a_hit() -> None:
    grader = PredictionGrader()

    assert grader.grade(_prediction(), None) == "pending"
    assert grader.grade(_prediction(verdict="unknown", blocked_at=None), None) == "ungraded"


def test_the_track_record_says_when_nothing_is_graded() -> None:
    grader = PredictionGrader()

    record = grader.tally(((_prediction(), None),))

    assert record.to_dict() == {"hits": 0, "misses": 0, "ungraded": 0, "pending": 1}
    assert "no graded predictions yet" in grader.describe(record)
    assert "%" not in grader.describe(record)


def test_the_ledger_keeps_one_prediction_and_one_outcome_per_run(tmp_path: Path) -> None:
    ledger, path = PredictionLedger(), tmp_path / "predictions.jsonl"

    assert ledger.predict(_prediction(), path) is True
    assert ledger.predict(_prediction(), path) is False
    assert ledger.record_outcome(_outcome(), path) is True
    assert ledger.record_outcome(_outcome(), path) is False
    assert ledger.pairs(path) == ((_prediction(), _outcome()),)


@pytest.mark.parametrize(
    ("changed", "message"),
    [
        (lambda ledger, path: ledger.predict(_prediction(verdict="yes"), path), "already"),
        (lambda ledger, path: ledger.record_outcome(_outcome(failed_at=None), path), "already"),
        (lambda ledger, path: ledger.record_outcome(_outcome("r2"), path), "no prediction"),
    ],
)
def test_history_cannot_be_rewritten_or_invented(tmp_path: Path, changed, message) -> None:
    ledger, path = PredictionLedger(), tmp_path / "predictions.jsonl"
    ledger.predict(_prediction(), path)
    ledger.record_outcome(_outcome(), path)

    with pytest.raises(ValueError, match=message):
        changed(ledger, path)


def test_a_failure_outside_the_predicted_path_is_refused(tmp_path: Path) -> None:
    ledger, path = PredictionLedger(), tmp_path / "predictions.jsonl"
    ledger.predict(_prediction(), path)

    with pytest.raises(ValueError, match="not a stage of run"):
        ledger.record_outcome(_outcome(failed_at="deploy"), path)


def test_an_outcome_needs_a_source(tmp_path: Path) -> None:
    ledger, path = PredictionLedger(), tmp_path / "predictions.jsonl"
    ledger.predict(_prediction(), path)

    with pytest.raises(ValueError, match="source"):
        ledger.record_outcome(RunOutcome("r1", None, " ", AT), path)


def test_a_tampered_ledger_is_reported_not_stepped_over(tmp_path: Path) -> None:
    ledger, path = PredictionLedger(), tmp_path / "predictions.jsonl"
    ledger.predict(_prediction(), path)
    path.write_text(path.read_text().replace('"no"', '"yes"'))

    with pytest.raises(ValueError, match="digest"):
        ledger.pairs(path)


def test_a_record_of_another_kind_is_reported(tmp_path: Path) -> None:
    ledger, path = PredictionLedger(), tmp_path / "predictions.jsonl"
    ledger.append("SomethingElse", {"run": "r1"}, path)

    with pytest.raises(ValueError, match="SomethingElse"):
        ledger.pairs(path)


def test_the_commands_record_grade_and_report_a_run(repo, capsys) -> None:  # noqa: F811
    root, models, runner = repo
    models.model = Model(name="llama:405b", size_gb=229.0, context_length=8192)
    ledger = root / ".vibey" / "feasibility-predictions.jsonl"

    assert (
        Cli.main(
            ["estimate", "--operation", "install", "--record-run", "r1"], services=_services(runner)
        )
        == 1
    )
    assert (
        Cli.main(
            ["estimate", "--operation", "install", "--record-run", "r1"], services=_services(runner)
        )
        == 1
    )
    assert PredictionLedger().pairs(ledger)[0][0].blocked_at == "install"
    capsys.readouterr()

    Cli.main(
        ["estimate", "--operation", "install", "--record-run", "r0"], services=_services(runner)
    )
    capsys.readouterr()

    graded = ["grade-run", "--run", "r1", "--failed-at", "install", "--source", "run 1"]
    assert Cli.main(graded) == 0
    assert "r1: hit" in (out := capsys.readouterr().out) and "1 hit(s), 0 miss(es)" in out

    assert Cli.main(["grade-run", "--run", "r1", "--completed", "--source", "run 1"]) == 2
    assert "already" in capsys.readouterr().err


def test_a_prediction_that_cannot_be_recorded_fails_the_command(repo, capsys) -> None:  # noqa: F811
    root, _, runner = repo
    (root / ".vibey").mkdir()
    (root / ".vibey" / "feasibility-predictions.jsonl").write_text("not json\n")

    assert (
        Cli.main(
            ["estimate", "--operation", "install", "--record-run", "r1"], services=_services(runner)
        )
        == 2
    )
    assert "not JSON" in capsys.readouterr().err


def test_the_published_report_carries_the_track_record(
    tmp_path: Path, monkeypatch, capsys, fake_gh
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".vibey-gh.toml").write_text('[platform]\nrepository = "owner/repo"\n')
    _scripted_forecast_gh(fake_gh)

    assert Cli.main(["forecast", "--no-record", "--json"]) == 0

    report = (tmp_path / "docs" / "estimate.md").read_text()
    assert "## Feasibility predictions" in report and "no graded predictions yet" in report
    assert '"feasibility_predictions"' in capsys.readouterr().out


def test_the_ledger_path_is_configurable_and_never_empty() -> None:
    table = EstimateConfig.from_table({"forecast": {"predictions": "p.jsonl"}})

    assert table.prediction_ledger == "p.jsonl"
    with pytest.raises(ValueError, match="predictions path"):
        EstimateConfig.from_table({"forecast": {"predictions": " "}})
