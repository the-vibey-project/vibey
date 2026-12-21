# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.services.engine_dispatch_config import EngineDispatchConfig

if TYPE_CHECKING:
    pass
    from vibey.domain.engine.services.dispatch_measurement import DispatchMeasurement
from vibey.domain.engine.models.dispatch_mode import DispatchMode
from vibey.domain.engine.models.local_session import LocalSession
from vibey.domain.engine.services.interfaces.dispatch_measurement_judge_interface import (
    DispatchMeasurementJudgeInterface,
)


class DispatchMeasurementJudge(DispatchMeasurementJudgeInterface):
    """Measures local-slot contention from recorded sessions, and decides whether a
    measurement is current. Pure; no state.

    The measurement is passive, over the project's own BUILD history, because the only
    experiment that could compare the two modes live is one that spends money on paid
    engines to find out -- which no unattended default may do (8.a, 8.b). A session is
    **contended** when it began while no local engine had a free slot: under `singleton`
    it queued behind the slot, and under `hybrid` it is a job that could have overflowed.
    Its **would-wait** is how long until a slot freed. `hybrid` wins only when enough
    sessions were seen, enough of them were contended, and the median contended session
    would have waited at least the overflow threshold -- otherwise hybrid would hold jobs
    and buy nothing, and `singleton` stands.
    """

    def fingerprint(
        self,
        config: EngineDispatchConfig,
        local_slots: Mapping[EngineId, int],
        implementation: str,
    ) -> str:
        """What a measurement is valid for: the local engines and their slots, every
        threshold the decision reads, the algorithm and the vibey that ran it. A change
        to any of them invalidates the measurement (ADR-0074)."""
        from vibey.domain.engine.services.engine_dispatch import EngineDispatch

        body = {
            "local_slots": sorted((e.value, n) for e, n in local_slots.items()),
            "overflow_after_seconds": config.overflow_after_seconds,
            "auto_window_hours": config.auto_window_hours,
            "auto_min_sessions": config.auto_min_sessions,
            "auto_min_contention": config.auto_min_contention,
            "algorithm": EngineDispatch.MEASUREMENT_ALGORITHM,
            "implementation": implementation,
        }
        encoded = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()

    def measure(
        self,
        sessions: Sequence[LocalSession],
        *,
        local_slots: Mapping[EngineId, int],
        config: EngineDispatchConfig,
        window_end: datetime,
        fingerprint: str,
    ) -> DispatchMeasurement:
        from vibey.domain.engine.services.dispatch_measurement import DispatchMeasurement

        window_seconds = config.auto_window_hours * 3600
        counted = tuple(
            s for s in sessions if s.engine_id in local_slots and s.ended_at >= s.started_at
        )
        waits = tuple(
            wait for s in counted if (wait := self._would_wait(s, counted, local_slots)) is not None
        )
        p50 = self._lower_median(waits)
        contended = len(waits)
        contention = contended / len(counted) if counted else 0.0
        if len(counted) < config.auto_min_sessions:
            winner = DispatchMode.SINGLETON
            reason = f"{len(counted)} sessions recorded, fewer than {config.auto_min_sessions}"
        elif contention < config.auto_min_contention:
            winner = DispatchMode.SINGLETON
            reason = (
                f"contention {contention:.3f} below {config.auto_min_contention:.3f}: "
                "local slots were seldom all occupied"
            )
        elif p50 < config.overflow_after_seconds:
            winner = DispatchMode.SINGLETON
            reason = (
                f"median contended wait {p50:.0f}s below the {config.overflow_after_seconds}s "
                "overflow threshold: hybrid would hold jobs and overflow none"
            )
        else:
            winner = DispatchMode.HYBRID
            reason = (
                f"contention {contention:.3f} and median contended wait {p50:.0f}s: "
                "jobs waited past the overflow threshold for a local slot"
            )
        return DispatchMeasurement(
            winner=winner,
            measured_at=window_end,
            window_seconds=window_seconds,
            sessions=len(counted),
            contended_sessions=contended,
            p50_contended_wait_seconds=p50,
            fingerprint=fingerprint,
            reason=reason,
        )

    def current(
        self,
        measurement: DispatchMeasurement | None,
        *,
        now: datetime,
        fingerprint: str,
        max_age: timedelta,
    ) -> DispatchMeasurement | None:
        """`measurement` if it may still decide, else None: missing, for another
        workload or implementation, from the future, or older than `max_age`."""
        from vibey.domain.engine.services.engine_dispatch import EngineDispatch

        if measurement is None or measurement.fingerprint != fingerprint:
            return None
        if measurement.algorithm != EngineDispatch.MEASUREMENT_ALGORITHM:
            return None
        age = now - measurement.measured_at
        if age < timedelta(0) or age > max_age:
            return None
        return measurement

    @staticmethod
    def _would_wait(
        session: LocalSession,
        sessions: Sequence[LocalSession],
        local_slots: Mapping[EngineId, int],
    ) -> float | None:
        """How long `session` would have waited for a local slot, or None when one was free
        as it began."""
        at = session.started_at
        frees: list[datetime] = []
        for engine_id, slots in local_slots.items():
            open_ends = sorted(
                other.ended_at
                for other in sessions
                if other is not session
                and other.engine_id is engine_id
                and other.started_at <= at < other.ended_at
            )
            if len(open_ends) < slots:
                return None
            # With n sessions open on s slots, one slot frees when n - s + 1 have ended.
            frees.append(open_ends[len(open_ends) - slots])
        # Never empty: a session is only measured when its engine is one of local_slots.
        return (min(frees) - at).total_seconds()

    @staticmethod
    def _lower_median(values: Sequence[float]) -> float:
        if not values:
            return 0.0
        ordered = sorted(values)
        return ordered[(len(ordered) - 1) // 2]
