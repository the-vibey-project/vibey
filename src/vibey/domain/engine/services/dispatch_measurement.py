# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.dispatch_mode import DispatchMode
from vibey.domain.engine.services.engine_dispatch import EngineDispatch
from vibey.domain.engine.services.interfaces.dispatch_measurement_interface import (
    DispatchMeasurementInterface,
)


@dataclass(frozen=True, slots=True)
class DispatchMeasurement(DispatchMeasurementInterface):
    """One recorded measurement of local-slot contention, and the mode it chose."""

    winner: DispatchMode
    measured_at: datetime
    window_seconds: int
    sessions: int
    contended_sessions: int
    p50_contended_wait_seconds: float
    fingerprint: str
    reason: str
    algorithm: str = EngineDispatch.MEASUREMENT_ALGORITHM

    @property
    def contention(self) -> float:
        return self.contended_sessions / self.sessions if self.sessions else 0.0

    def payload(self) -> dict[str, object]:
        return {
            "winner": self.winner.value,
            "measured_at": self.measured_at.isoformat(),
            "window_seconds": self.window_seconds,
            "sessions": self.sessions,
            "contended_sessions": self.contended_sessions,
            "contention": round(self.contention, 6),
            "p50_contended_wait_seconds": round(self.p50_contended_wait_seconds, 3),
            "fingerprint": self.fingerprint,
            "reason": self.reason,
            "algorithm": self.algorithm,
        }

    @classmethod
    def from_payload(cls, payload: Mapping[str, object]) -> DispatchMeasurement | None:
        """A stored measurement, or None for one this version cannot read -- an
        invalid measurement is no measurement (ADR-0074)."""
        try:
            winner = DispatchMode(str(payload["winner"]))
            measured_at = datetime.fromisoformat(str(payload["measured_at"]))
            window, sessions, contended, wait = (
                cls._number(payload[key])
                for key in (
                    "window_seconds",
                    "sessions",
                    "contended_sessions",
                    "p50_contended_wait_seconds",
                )
            )
            fingerprint = payload["fingerprint"]
            algorithm = payload["algorithm"]
        except (KeyError, ValueError):
            return None
        if (
            winner is DispatchMode.AUTO
            or measured_at.tzinfo is None
            or window is None
            or sessions is None
            or contended is None
            or wait is None
            or not isinstance(fingerprint, str)
            or not isinstance(algorithm, str)
        ):
            return None
        return cls(
            winner=winner,
            measured_at=measured_at,
            window_seconds=int(window),
            sessions=int(sessions),
            contended_sessions=int(contended),
            p50_contended_wait_seconds=wait,
            fingerprint=fingerprint,
            reason=str(payload.get("reason", "")),
            algorithm=algorithm,
        )

    @staticmethod
    def _number(value: object) -> float | None:
        # bool is an int to isinstance; a count stored as `true` is not a count.
        if isinstance(value, bool) or not isinstance(value, int | float):
            return None
        return float(value)
