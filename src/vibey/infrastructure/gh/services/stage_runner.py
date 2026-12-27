# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import signal
import subprocess
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from vibey.infrastructure.gh.models.run_outcome import RunOutcome
from vibey.infrastructure.gh.models.stage_observation import StageObservation
from vibey.infrastructure.gh.repositories.prediction_ledger import PredictionLedger
from vibey.infrastructure.gh.services.interfaces.stage_runner_interface import (
    StageRunnerInterface,
)


class StageRunner(StageRunnerInterface):
    """Runs one stage of a predicted run and records what it was seen to do.

    The outcome follows from the stages: the first that fails is where the run failed, and
    the run completed only when every predicted stage was seen to pass, in order. It never
    consults the verdict, so a job predicted to fail is run like any other.
    """

    CANCELLED = (signal.SIGINT, signal.SIGTERM)

    def __init__(
        self,
        *,
        run: Callable[..., subprocess.CompletedProcess[bytes]] = subprocess.run,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._run = run
        self._monotonic = monotonic

    def run(self, run: str, stage: str, command: Sequence[str], path: Path) -> int:
        """The command's exit code (128 + the signal, if one ended it)."""
        ledger = PredictionLedger()
        remaining = self._remaining(ledger, run, stage, command, path)
        start = self._monotonic()
        code = self._run(list(command), check=False).returncode
        seconds = max(0.0, self._monotonic() - start)
        status = code if code >= 0 else 128 - code
        if -code in StageRunner.CANCELLED:
            return status
        at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        program = Path(command[0]).name
        ledger.observe(StageObservation(run, stage, program, status, seconds, at), path)
        if status or not remaining:
            source = f"observed by vibey-gh run-stage: {program} exited {status}"
            ledger.record_outcome(RunOutcome(run, stage if status else None, source, at), path)
        return status

    @staticmethod
    def _remaining(
        ledger: PredictionLedger, run: str, stage: str, command: Sequence[str], path: Path
    ) -> tuple[str, ...]:
        """The stages after `stage`, once running it now would be a true observation."""
        if not command:
            raise ValueError("run-stage needs a command after `--`")
        known = {
            prediction.run: (prediction, outcome) for prediction, outcome in ledger.pairs(path)
        }
        if run not in known:
            raise ValueError(f"run {run!r} has no prediction: `estimate --record-run` comes first")
        prediction, outcome = known[run]
        if stage not in prediction.stages:
            raise ValueError(
                f"{stage!r} is not a stage of run {run!r}: {', '.join(prediction.stages)}"
            )
        if outcome is not None:
            raise ValueError(f"run {run!r} already has an outcome")
        done = {observation.stage for observation in ledger.observed_stages(run, path)}
        if stage in done:
            raise ValueError(f"stage {stage!r} of run {run!r} is already recorded")
        position = prediction.stages.index(stage)
        unseen = [name for name in prediction.stages[:position] if name not in done]
        if unseen:
            raise ValueError(f"{', '.join(unseen)} must be recorded before {stage!r}")
        return prediction.stages[position + 1 :]
