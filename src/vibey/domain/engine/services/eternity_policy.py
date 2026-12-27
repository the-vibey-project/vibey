# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ETERNITY: run for ever without wearing the host out (#1178).

One lane at a time, a duty cycle below full (0.8 by default), and a back-off when the host
says it is strained. It adjusts itself: a strained look waits longer each time and lowers the
duty cycle, and each lane finished raises the duty cycle back toward its target. Leaving the
strain needs the reading to clear the limit by `recovery_margin`, so it does not oscillate.
An unread signal is listed as unmeasured and never counted as healthy or unhealthy.
"""

from __future__ import annotations

from dataclasses import replace

from vibey.domain.engine.models.eternity_decision import EternityDecision
from vibey.domain.engine.models.eternity_envelope import EternityEnvelope
from vibey.domain.engine.models.eternity_hold import EternityHold
from vibey.domain.engine.models.eternity_state import EternityState
from vibey.domain.engine.models.host_reading import HostReading
from vibey.domain.engine.services.interfaces.eternity_policy_interface import (
    EternityPolicyInterface,
)


class EternityPolicy(EternityPolicyInterface):
    def judge(
        self,
        state: EternityState,
        reading: HostReading,
        envelope: EternityEnvelope,
        now: float,
    ) -> EternityDecision:
        duty = envelope.duty_cycle if state.duty is None else state.duty
        if now < state.rest_until:
            return EternityDecision(
                replace(state, duty=duty),
                EternityHold("rest", f"resting for {state.rest_until - now:.0f}s"),
            )
        margin = envelope.recovery_margin if state.strain else 0.0
        strains: list[str] = []
        unmeasured: list[str] = []
        free = reading.free_fraction
        if free is None:
            unmeasured.append("free memory")
        elif free < min(envelope.free_memory_floor + margin, 1.0):
            strains.append(f"free memory {free:.0%}")
        if reading.thermal is None:
            unmeasured.append("thermals")
        elif reading.thermal < min(envelope.thermal_floor + margin, 1.0):
            strains.append(f"thermally throttled to {reading.thermal:.0%}")
        load = reading.load_per_cpu
        if load is None:
            unmeasured.append("load")
        elif load > envelope.load_ceiling - margin:
            strains.append(f"load {load:.2f} per CPU")
        rate = self._swap_rate(state, reading, envelope, now)
        if rate is None:
            unmeasured.append("swap rate")
        elif rate > envelope.swapout_pages_per_minute:
            strains.append(f"swapping {rate:.0f} pages a minute")
        if envelope.require_ac:
            if reading.on_ac is None:
                unmeasured.append("power")
            elif not reading.on_ac:
                strains.append("running on battery")
        kept = state
        aged = state.swapouts is None or now - state.swapouts_at >= envelope.swap_window_seconds
        if reading.swapouts is not None and aged:
            kept = replace(state, swapouts=reading.swapouts, swapouts_at=now)
        if not strains:
            return EternityDecision(
                replace(kept, duty=duty, strain=0), unmeasured=tuple(unmeasured)
            )
        wait = min(envelope.backoff_seconds * 2**state.strain, envelope.max_backoff_seconds)
        held = replace(
            kept,
            duty=max(duty - envelope.duty_step, envelope.duty_floor),
            strain=state.strain + 1,
            rest_until=now + wait,
        )
        return EternityDecision(
            held,
            EternityHold("host", f"backing off {wait:.0f}s: {', '.join(strains)}"),
            tuple(unmeasured),
        )

    def finished(
        self,
        state: EternityState,
        busy_seconds: float,
        envelope: EternityEnvelope,
        now: float,
    ) -> EternityState:
        duty = envelope.duty_cycle if state.duty is None else state.duty
        rest = max(busy_seconds, 0.0) * (1 - duty) / duty
        return replace(
            state,
            duty=min(duty + envelope.duty_step, envelope.duty_cycle),
            rest_until=now + rest,
        )

    @staticmethod
    def _swap_rate(
        state: EternityState, reading: HostReading, envelope: EternityEnvelope, now: float
    ) -> float | None:
        """Pages a minute since the baseline; None without one a full window old."""
        span = now - state.swapouts_at
        if reading.swapouts is None or state.swapouts is None:
            return None
        if span <= 0 or span < envelope.swap_window_seconds:
            return None
        return max(reading.swapouts - state.swapouts, 0) * 60 / span
