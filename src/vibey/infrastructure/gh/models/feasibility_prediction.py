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
    # What φ is fitted from (#1561): the measured coordinates, and the duration predicted
    # before dilation. Absent from a record that had neither.
    coordinates: tuple[tuple[str, float], ...] = ()
    base_seconds: float | None = None

    def to_payload(self) -> dict[str, Any]:
        payload = {**asdict(self), "stages": list(self.stages)}
        coordinates = dict(payload.pop("coordinates"))
        if coordinates:
            payload["coordinates"] = coordinates
        if payload["base_seconds"] is None:
            del payload["base_seconds"]
        return payload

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
            coordinates=tuple(
                (str(name), float(value)) for name, value in payload.get("coordinates", {}).items()
            ),
            base_seconds=(
                None if payload.get("base_seconds") is None else float(payload["base_seconds"])
            ),
        )
