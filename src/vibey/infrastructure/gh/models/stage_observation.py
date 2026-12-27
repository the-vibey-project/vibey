# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class StageObservation:
    """What one stage of a predicted run was seen to do."""

    run: str
    stage: str
    program: str
    exit_code: int
    seconds: float
    recorded_at: str

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> StageObservation:
        return cls(
            run=str(payload["run"]),
            stage=str(payload["stage"]),
            program=str(payload["program"]),
            exit_code=int(payload["exit_code"]),
            seconds=float(payload["seconds"]),
            recorded_at=str(payload["recorded_at"]),
        )
