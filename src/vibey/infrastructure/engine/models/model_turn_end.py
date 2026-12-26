# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from vibey.infrastructure.engine.models.model_turn_start import ModelTurnStart


@dataclass(frozen=True, slots=True)
class ModelTurnEnd:
    """How one turn ended. Tokens and `server_timings` (whole milliseconds) are summed
    over every request the turn made; `attempts` says how many that was. A token count
    is None when no reply carried one."""

    start: ModelTurnStart
    ended_at: datetime
    input_tokens: int | None
    output_tokens: int | None
    server_timings: Mapping[str, int]
    error: str | None
    attempts: int
