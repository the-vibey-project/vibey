# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from vibey.infrastructure.gh.services.interfaces.turn_outcome_interface import TurnOutcomeInterface


@dataclass(frozen=True)
class TurnOutcome(TurnOutcomeInterface):
    """What one replayed turn did."""

    segment: int
    turn_id: str
    worker: int
    started_s: float
    ended_s: float
    status: int
    error: str
    done_reason: str
    prompt_tokens: int
    output_tokens: int
    prompt_ms: float
    output_ms: float
    recorded_input_tokens: int
    first_in_segment: bool
    signature: str
    exact: str

    @property
    def ok(self) -> bool:
        return self.status == 200 and not self.error

    @property
    def wall_s(self) -> float:
        return self.ended_s - self.started_s

    def as_dict(self) -> dict[str, Any]:
        return {**asdict(self), "wall_s": round(self.wall_s, 3)}
