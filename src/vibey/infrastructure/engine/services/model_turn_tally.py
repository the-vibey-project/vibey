# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from datetime import datetime

from vibey.infrastructure.engine.models.model_turn_end import ModelTurnEnd
from vibey.infrastructure.engine.models.model_turn_start import ModelTurnStart
from vibey.infrastructure.engine.services.interfaces.model_turn_tally_interface import (
    ModelTurnTallyInterface,
)


class ModelTurnTally(ModelTurnTallyInterface):
    """Sums what Ollama reports beside each reply of one turn. One turn, one tally."""

    _NS_PER_MS = 1_000_000
    _TIMINGS = (
        ("total_ms", "total_duration"),
        ("load_ms", "load_duration"),
        ("prompt_eval_ms", "prompt_eval_duration"),
        ("eval_ms", "eval_duration"),
    )

    def __init__(self) -> None:
        self._attempts = 0
        self._sums: dict[str, int] = {}

    def sent(self) -> None:
        """One request has gone to the model."""
        self._attempts += 1

    def add(self, body: Mapping[str, object]) -> None:
        """Count one reply. A `bool` or anything that is not an `int` is not a count."""
        for key in ("prompt_eval_count", "eval_count", *(source for _, source in self._TIMINGS)):
            value = body.get(key)
            if isinstance(value, int) and not isinstance(value, bool):
                self._sums[key] = self._sums.get(key, 0) + value

    def end(self, start: ModelTurnStart, ended_at: datetime, error: str | None) -> ModelTurnEnd:
        return ModelTurnEnd(
            start=start,
            ended_at=ended_at,
            input_tokens=self._sums.get("prompt_eval_count"),
            output_tokens=self._sums.get("eval_count"),
            server_timings={
                name: self._sums[source] // self._NS_PER_MS
                for name, source in self._TIMINGS
                if source in self._sums
            },
            error=error,
            attempts=self._attempts,
        )
