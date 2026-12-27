# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, ClassVar

from vibey.domain.engine.models.available import Available
from vibey.domain.engine.models.backoff_probe import BackoffProbe
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.deadline_probe import DeadlineProbe
from vibey.domain.engine.models.engine_capacity import EngineCapacity
from vibey.domain.engine.models.unrecognized_circuit_state import UnrecognizedCircuitState
from vibey.domain.engine.models.window_exhausted import WindowExhausted
from vibey.domain.engine.services.interfaces.circuit_interface import CircuitInterface
from vibey.domain.engine.services.interfaces.stored_value_parser_interface import (
    StoredValueParserInterface,
)
from vibey.domain.engine.services.stored_value_parser import StoredValueParser

if TYPE_CHECKING:
    from vibey.domain.engine.services.engine_failure_policy import EngineFailurePolicy

type StoredCircuitState = CircuitState | UnrecognizedCircuitState


@dataclass(frozen=True, slots=True)
class Circuit(CircuitInterface):
    CIRCUIT_STATE_PARSER: ClassVar[
        StoredValueParserInterface[CircuitState, UnrecognizedCircuitState]
    ] = StoredValueParser(CircuitState, UnrecognizedCircuitState)

    """The parser every reader of `engine_health.circuit` shares. Stateless."""

    ProbeSchedule = DeadlineProbe | BackoffProbe

    state: CircuitState
    capacity: EngineCapacity.CapacityState
    probe: ProbeSchedule | None
    consecutive_failures: int = 0
    ewma_failure: float = 0.0

    @staticmethod
    def _jitter(*, seed: bytes, spread: timedelta = timedelta(seconds=30)) -> timedelta:
        """Deterministic pseudo-jitter derived from the seed bytes, so the same
        inputs always produce the same schedule (rotation.py's determinism
        property depends on functions like this staying pure)."""
        digest = hashlib.sha256(seed).digest()
        fraction = int.from_bytes(digest[:4], "big") / 0xFFFFFFFF
        return timedelta(seconds=spread.total_seconds() * fraction)

    @staticmethod
    def _backoff(
        attempt: int,
        *,
        base: timedelta = timedelta(seconds=2),
        floor: timedelta = timedelta(0),
        cap: timedelta,
    ) -> timedelta:
        if attempt < 0:
            attempt = 0
        # Cap the exponent itself, not just the result: 2**attempt as a plain int
        # can outgrow timedelta's internal range long before the value is
        # clamped to `cap`, so an unbounded attempt count must never reach the
        # multiplication uncapped.
        capped_attempt = min(attempt, 32)
        multiplier: int = 2**capped_attempt
        delay = base * multiplier
        if delay < floor:
            delay = floor
        if delay > cap:
            delay = cap
        return delay

    @staticmethod
    def schedule_probe(
        capacity: EngineCapacity.CapacityState, *, now: datetime, attempt: int
    ) -> Circuit.ProbeSchedule | None:
        """The type system carries the rule: CreditsExhausted can only ever
        produce a BackoffProbe, never a DeadlineProbe -- because there is no
        deadline."""
        match capacity:
            case Available():
                return None
            case WindowExhausted(resets_at=dt) if dt is not None:
                seed = f"window:{dt.isoformat()}:{attempt}".encode()
                return DeadlineProbe(at=dt + Circuit._jitter(seed=seed))
            case WindowExhausted():
                delay = Circuit._backoff(attempt, cap=timedelta(minutes=5))
                return BackoffProbe(next_at=now + delay, attempt=attempt)
            case CreditsExhausted():
                delay = Circuit._backoff(
                    attempt, floor=timedelta(minutes=5), cap=timedelta(minutes=30)
                )
                return BackoffProbe(next_at=now + delay, attempt=attempt)
            case _:
                return None  # AuthenticationFailed or unknown -- waiting cannot fix credentials

    ENGINE_FAILURE_THRESHOLD: ClassVar = 3

    """Consecutive ENGINE-class failures that open an engine's circuit."""

    ENGINE_FAILURE_PROBE_BASE: ClassVar = timedelta(minutes=5)

    """Probe delay when the failure threshold is first reached."""

    ENGINE_FAILURE_PROBE_CAP: ClassVar = timedelta(minutes=30)

    """Maximum delay between probes of an engine that keeps failing."""

    @classmethod
    @functools.cache
    def engine_failure_policy(cls) -> EngineFailurePolicy:
        from vibey.domain.engine.services.engine_failure_policy import EngineFailurePolicy

        return EngineFailurePolicy()

    """The shared default, annotated so static typing verifies its interface."""
