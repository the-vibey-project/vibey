# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import cast

from vibey.infrastructure.gh.models.feasibility_prediction import FeasibilityPrediction
from vibey.infrastructure.gh.models.run_outcome import RunOutcome
from vibey.infrastructure.gh.models.stage_observation import StageObservation
from vibey.infrastructure.gh.repositories.delivery_estimate_ledger import DeliveryEstimateLedger
from vibey.infrastructure.gh.repositories.estimate_ledger import EstimateLedger
from vibey.infrastructure.gh.repositories.interfaces.prediction_ledger_interface import (
    PredictionLedgerInterface,
)


class PredictionLedger(PredictionLedgerInterface):
    """One prediction and one outcome per run, append-only and digest-chained.

    The chain is `DeliveryEstimateLedger`'s, read and verified by its own reader. A second,
    different record for a run is refused: a prediction edited after the fact grades nothing.
    """

    PREDICTED = "FeasibilityPredicted"
    OUTCOME = "FeasibilityOutcomeRecorded"
    STAGE = "FeasibilityStageObserved"

    def predict(self, prediction: FeasibilityPrediction, path: Path) -> bool:
        return self._once(PredictionLedger.PREDICTED, prediction.to_payload(), path)

    def record_outcome(self, outcome: RunOutcome, path: Path) -> bool:
        if not outcome.source.strip():
            raise ValueError("an outcome needs a source: the run, log or page that shows it")
        known = {prediction.run: prediction for prediction, _ in self.pairs(path)}
        prediction = known.get(outcome.run)
        if prediction is None:
            raise ValueError(f"run {outcome.run!r} has no prediction to grade")
        if outcome.failed_at is not None and outcome.failed_at not in prediction.stages:
            raise ValueError(
                f"{outcome.failed_at!r} is not a stage of run {outcome.run!r}:"
                f" {', '.join(prediction.stages)}"
            )
        return self._once(PredictionLedger.OUTCOME, outcome.to_payload(), path)

    def pairs(self, path: Path) -> tuple[tuple[FeasibilityPrediction, RunOutcome | None], ...]:
        predictions: dict[str, FeasibilityPrediction] = {}
        outcomes: dict[str, RunOutcome] = {}
        for record in DeliveryEstimateLedger()._records(path):
            kind, payload = record.get("kind"), cast(Mapping[str, object], record["payload"])
            if kind == PredictionLedger.PREDICTED:
                prediction = FeasibilityPrediction.from_payload(payload)
                predictions[prediction.run] = prediction
            elif kind == PredictionLedger.OUTCOME:
                outcome = RunOutcome.from_payload(payload)
                outcomes[outcome.run] = outcome
            elif kind != PredictionLedger.STAGE:
                raise ValueError(f"prediction ledger holds an unknown record kind: {kind}")
        return tuple((prediction, outcomes.get(run)) for run, prediction in predictions.items())

    def observe(self, observation: StageObservation, path: Path) -> None:
        self.append(PredictionLedger.STAGE, observation.to_payload(), path)

    def observed_stages(self, run: str, path: Path) -> tuple[StageObservation, ...]:
        return tuple(
            StageObservation.from_payload(cast(Mapping[str, object], record["payload"]))
            for record in DeliveryEstimateLedger()._records(path)
            if record.get("kind") == PredictionLedger.STAGE
            and cast(Mapping[str, object], record["payload"]).get("run") == run
        )

    def append(self, kind: str, payload: Mapping[str, object], path: Path) -> None:
        records = DeliveryEstimateLedger()._records(path)
        envelope: dict[str, object] = {
            "seq": len(records) + 1,
            "kind": kind,
            "previous_digest": records[-1]["digest"] if records else EstimateLedger._GENESIS,
            "payload": dict(payload),
        }
        envelope["digest"] = EstimateLedger._digest(envelope)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(envelope, sort_keys=True, separators=(",", ":")) + "\n")

    def _once(self, kind: str, payload: Mapping[str, object], path: Path) -> bool:
        """Append, unless this run already has this kind of record: the same one again is a
        replay and writes nothing."""
        for record in DeliveryEstimateLedger()._records(path):
            stored = cast(Mapping[str, object], record["payload"])
            if record.get("kind") != kind or stored.get("run") != payload["run"]:
                continue
            if self._claim(stored) == self._claim(payload):
                return False
            raise ValueError(f"run {payload['run']!r} already has a different {kind} record")
        self.append(kind, payload, path)
        return True

    @staticmethod
    def _claim(payload: Mapping[str, object]) -> Mapping[str, object]:
        # The state read beside a prediction moves between runs of the same command; the
        # first record stands, so a replay writes nothing rather than being refused.
        unclaimed = ("recorded_at", "coordinates")
        return {key: value for key, value in payload.items() if key not in unclaimed}
