# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The duration dilation is fitted only from enough graded runs, and only then does an
estimate rank repairs (ADR gh/0005, #1561)."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from tests.infrastructure.gh.test_delivery_estimate import _full_usage, _history
from tests.infrastructure.gh.test_operation_estimate import (  # noqa: F401
    _estimator,
    _services,
    repo,
)
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.models.estimate_config import EstimateConfig
from vibey.infrastructure.gh.models.feasibility_prediction import FeasibilityPrediction
from vibey.infrastructure.gh.models.phi_fit import PhiFit
from vibey.infrastructure.gh.models.run_outcome import RunOutcome
from vibey.infrastructure.gh.repositories.prediction_ledger import PredictionLedger
from vibey.infrastructure.gh.services.delivery_estimator import DeliveryEstimator
from vibey.infrastructure.gh.services.interfaces.phi_fitter_interface import PhiFitterInterface
from vibey.infrastructure.gh.services.interfaces.repair_ranker_interface import (
    RepairRankerInterface,
)
from vibey.infrastructure.gh.services.phi_fitter import PhiFitter
from vibey.infrastructure.gh.services.repair_ranker import RepairRanker
from vibey.infrastructure.gh.services.state_vector import StateVector

AT = "2026-12-27T00:00:00Z"
VALUES = (1.0, 0.8, 0.6, 0.4, 0.2)


def _z(value: float) -> float:
    return math.log(PhiFitter.dilation(value, floor=0.1, epsilon=0.01))


def _pair(
    index: int, coordinates: dict[str, float], ratio: float
) -> tuple[FeasibilityPrediction, RunOutcome]:
    run = f"r{index}"
    prediction = FeasibilityPrediction(
        run,
        "develop",
        "install",
        ("install",),
        "yes",
        None,
        1.0,
        AT,
        coordinates=tuple(coordinates.items()),
        base_seconds=100.0,
    )
    return prediction, RunOutcome(run, None, "run log", AT, elapsed_seconds=100.0 * ratio)


def _runs(count: int = 30, k: float = 2.0) -> list[tuple[FeasibilityPrediction, RunOutcome]]:
    return [
        _pair(
            i,
            {"hardware.availability": VALUES[i % 5]},
            math.exp(k * _z(VALUES[i % 5])),
        )
        for i in range(count)
    ]


def _fitted(**exponents: float) -> PhiFit:
    return PhiFit(
        n=30,
        required_n=30,
        fitted=True,
        reason="fitted from 30 graded runs",
        version=PhiFitter.VERSION,
        floor=0.1,
        epsilon=0.01,
        ridge=1.0,
        min_varied=8,
        exponents=tuple(exponents.items()),
    )


def test_below_n_graded_runs_nothing_is_fitted_and_n_is_recorded() -> None:
    assert isinstance(PhiFitter(), PhiFitterInterface)

    fit = PhiFitter().fit(_runs(29))

    assert (fit.n, fit.required_n, fit.fitted) == (29, 30, False)
    assert fit.reason == "29 of 30 graded runs"
    assert fit.exponents == () and fit.digest is None


def test_an_ungraded_or_unmeasured_run_never_counts() -> None:
    prediction, outcome = _pair(0, {"hardware.availability": 0.5}, 2.0)
    bare = FeasibilityPrediction("b", "develop", "install", ("install",), "yes", None, 1.0, AT)
    untimed = RunOutcome("r0", None, "run log", AT)
    failed = RunOutcome("r0", "install", "run log", AT, elapsed_seconds=5.0)

    fit = PhiFitter().fit(
        [(prediction, None), (prediction, untimed), (prediction, failed), (bare, outcome)]
    )

    assert fit.n == 0


def test_n_graded_runs_fit_the_exponent_the_runs_show() -> None:
    fit = PhiFitter().fit(_runs())

    assert fit.fitted and fit.reason == "fitted from 30 graded runs"
    assert dict(fit.exponents) == pytest.approx({"hardware": 2.0})
    assert fit.pooled == pytest.approx(2.0) and fit.intercept == pytest.approx(0.0, abs=1e-9)
    assert fit.error is not None and fit.error_unfitted is not None
    assert fit.error < fit.error_unfitted
    assert fit.digest == PhiFitter().fit(_runs()).digest
    assert fit.to_dict()["exponents"] == dict(fit.exponents)


def test_a_material_that_does_not_vary_earns_no_exponent() -> None:
    runs = [_pair(i, {"hardware.availability": 0.5}, 2.0) for i in range(30)]

    fit = PhiFitter().fit(runs)

    assert not fit.fitted and fit.exponents == ()
    assert "no material varies enough" in fit.reason and fit.reason.startswith("30 of 30")


def test_a_shortfall_never_shortens_a_run() -> None:
    runs = [
        _pair(
            i,
            {"hardware.availability": VALUES[i % 5], "software.availability": VALUES[i // 5 % 5]},
            math.exp(2.0 * _z(VALUES[i % 5]) - 0.5 * _z(VALUES[i // 5 % 5])),
        )
        for i in range(50)
    ]

    fit = PhiFitter(ridge=1e-6).fit(runs)

    assert fit.fitted and [material for material, _ in fit.exponents] == ["hardware"]
    faster = PhiFitter().fit(_runs(k=-1.0))
    assert not faster.fitted and faster.pooled == 0.0 and faster.exponents == ()


def test_a_fit_no_better_than_no_dilation_is_refused() -> None:
    runs = [
        _pair(
            i,
            {"hardware.availability": VALUES[i % 5]},
            math.exp((0.1 if i % 2 else -0.1) + 0.001 * _z(VALUES[i % 5])),
        )
        for i in range(30)
    ]

    fit = PhiFitter().fit(runs)

    assert not fit.fitted and "leave-one-out" in fit.reason
    assert fit.error is not None and fit.error_unfitted is not None
    assert fit.error >= fit.error_unfitted


def test_the_ranking_puts_shortfalls_first_then_the_derivative() -> None:
    ranker = RepairRanker()
    assert isinstance(ranker, RepairRankerInterface)
    state = StateVector.unknown().with_measurements(
        (
            Coordinate("hardware", "availability", 0.5, "test", 1.0),
            Coordinate("hardware", "stability", 1.0, "test", 1.0),
            Coordinate("hardware", "reliability", 0.3, "test", 1.0),
            Coordinate("software", "availability", 0.2, "test", 1.0),
            Coordinate("agency", "availability", 0.0, "test", 1.0),
        )
    )

    ranked = ranker.rank(
        state.coordinates, _fitted(hardware=1.0), shortfalls=("agency.availability",)
    )

    assert [c.coordinate for c in ranked] == [
        "agency.availability",
        "hardware.reliability",
        "hardware.availability",
    ]
    assert ranked[0].derivative is None
    assert ranked[1].derivative == pytest.approx(1.0 / 0.2)
    assert ranked[1].to_dict()["k"] == 1.0
    assert "network.availability" in ranker.measure_first(state.coordinates)
    assert ranker.rank(state.coordinates, PhiFitter().fit(())) == ()


def test_the_estimate_says_no_gradient_until_fitted() -> None:
    result = _estimator().estimate("develop")

    repair = result.as_dict()["repair"]
    assert repair["ranking"] is None and (repair["n"], repair["required_n"]) == (0, 30)
    line = "no gradient yet: 0 of 30 graded runs; phi is configured, not fitted"
    assert repair["reason"] == line
    assert f"repair ranking: {line}" in "\n".join(result.lines())


def test_the_estimate_ranks_once_fitted() -> None:
    result = _estimator(phi_fit=_fitted(hardware=1.0)).estimate("develop")

    repair = result.as_dict()["repair"]
    text = "\n".join(result.lines())
    assert repair["ranking"] == [] and repair["reason"] is None
    assert "repair ranking: nothing below peak (phi fitted from 30 of 30" in text
    assert "measure first: " in text and "agency.availability" in repair["measure_first"]


@pytest.mark.parametrize(
    ("fit", "value", "line"),
    [
        (None, 0.5, "first repair: no gradient yet: 0 of 30 graded runs"),
        (_fitted(hardware=1.0), 0.5, "first repair candidates: hardware.availability"),
        (_fitted(hardware=1.0), 1.0, "first repair: nothing measured below peak"),
    ],
)
def test_the_forecast_ranks_only_from_a_fit(fit: PhiFit | None, value: float, line: str) -> None:
    state = StateVector.unknown().with_measurements(
        (Coordinate("hardware", "availability", value, "test", 1.0),)
    )

    forecast = DeliveryEstimator().calculate(
        _history(),
        _full_usage(),
        state=state,
        recorded_at=AT,
        source_fingerprint="f",
        phi_fit=fit,
    )

    assert any(line in text for text in forecast.lines())
    assert forecast.as_dict()["time"]["phi_fit"]["required_n"] == 30
    assert bool(forecast.first_repair) is (fit is not None and value < 1.0)


def test_the_state_and_times_are_recorded_for_the_fit(tmp_path: Path) -> None:
    ledger, path = PredictionLedger(), tmp_path / "p.jsonl"
    prediction, outcome = _pair(0, {"hardware.availability": 0.5}, 2.0)
    assert ledger.predict(prediction, path) and ledger.record_outcome(outcome, path)
    moved, _ = _pair(0, {"hardware.availability": 0.4}, 2.0)

    assert ledger.predict(moved, path) is False
    assert ledger.pairs(path) == ((prediction, outcome),)


def test_the_commands_keep_what_the_fit_needs(repo, capsys) -> None:  # noqa: F811
    root, _, runner = repo
    ledger = root / ".vibey" / "feasibility-predictions.jsonl"
    argv = ["estimate", "--operation", "install", "--record-run", "r1", "--base-seconds", "60"]
    Cli.main(argv, services=_services(runner))
    graded = ["grade-run", "--run", "r1", "--completed", "--source", "run 1", "--seconds", "90"]
    assert Cli.main(graded) == 0

    prediction, outcome = PredictionLedger().pairs(ledger)[0]
    assert prediction.base_seconds == 60.0 and prediction.coordinates
    assert outcome is not None and outcome.elapsed_seconds == 90.0
    capsys.readouterr()
    Cli.main(["estimate", "--operation", "install"], services=_services(runner))
    assert "no gradient yet: 1 of 30 graded runs" in capsys.readouterr().out

    ledger.write_text("not json\n")
    Cli.main(["estimate", "--operation", "install"], services=_services(runner))
    assert "the prediction ledger is unreadable" in capsys.readouterr().out


@pytest.mark.parametrize("seconds", ["0", "-1", "inf"])
def test_a_duration_must_be_a_positive_number(seconds: str, capsys) -> None:
    with pytest.raises(SystemExit):
        Cli.main(["grade-run", "--run", "r", "--completed", "--source", "s", "--seconds", seconds])
    assert "positive number of seconds" in capsys.readouterr().err


def test_the_thresholds_are_configuration() -> None:
    config = EstimateConfig.from_table(
        {"phi": {"min_graded_runs": 5, "min_varied": 2, "ridge": 0.5}}
    )

    assert (config.phi_min_graded_runs, config.phi_min_varied, config.phi_ridge) == (5, 2, 0.5)
    assert EstimateConfig().phi_min_graded_runs == 30


@pytest.mark.parametrize(
    ("table", "error"),
    [
        ({"phi": 1}, TypeError),
        ({"phi": {"min_graded_runs": 0}}, ValueError),
        ({"phi": {"min_varied": True}}, ValueError),
        ({"phi": {"ridge": 0}}, ValueError),
    ],
)
def test_a_bad_threshold_is_refused(table: dict, error: type[Exception]) -> None:
    with pytest.raises(error, match="estimate"):
        EstimateConfig.from_table(table)
