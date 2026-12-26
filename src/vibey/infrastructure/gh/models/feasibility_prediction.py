# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class FeasibilityPrediction:
    """What the estimator said about one run, before it ran."""

    run: str
    operation: str
    start: str
    stages: tuple[str, ...]
    verdict: str
    blocked_at: str | None
    confidence: float
    recorded_at: str

    def to_payload(self) -> dict[str, Any]:
        return {**asdict(self), "stages": list(self.stages)}

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> FeasibilityPrediction:
        return cls(
            run=str(payload["run"]),
            operation=str(payload["operation"]),
            start=str(payload["start"]),
            stages=tuple(str(stage) for stage in payload["stages"]),
            verdict=str(payload["verdict"]),
            blocked_at=None if payload["blocked_at"] is None else str(payload["blocked_at"]),
            confidence=float(payload["confidence"]),
            recorded_at=str(payload["recorded_at"]),
        )
