# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class RunOutcome:
    """What one run did: completed, or failed at a named stage, and where that is shown."""

    run: str
    failed_at: str | None
    source: str
    recorded_at: str
    elapsed_seconds: float | None = None  # how long the run took, for φ (#1561)

    def to_payload(self) -> dict[str, Any]:
        payload = asdict(self)
        if payload["elapsed_seconds"] is None:
            del payload["elapsed_seconds"]
        return payload

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> RunOutcome:
        return cls(
            run=str(payload["run"]),
            failed_at=None if payload["failed_at"] is None else str(payload["failed_at"]),
            source=str(payload["source"]),
            recorded_at=str(payload["recorded_at"]),
            elapsed_seconds=(
                None
                if payload.get("elapsed_seconds") is None
                else float(payload["elapsed_seconds"])
            ),
        )
