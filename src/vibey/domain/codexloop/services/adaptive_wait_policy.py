# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from random import random
from typing import assert_never

from vibey.domain.codexloop.models.auth_failed import AuthFailed
from vibey.domain.codexloop.models.available import Available
from vibey.domain.codexloop.models.quota_exhausted import QuotaExhausted
from vibey.domain.codexloop.models.throttle_exhausted import ThrottleExhausted
from vibey.domain.codexloop.models.transient_backend_error import TransientBackendError
from vibey.domain.codexloop.models.wait_config import WaitConfig
from vibey.domain.codexloop.models.window_exhausted import WindowExhausted
from vibey.domain.codexloop.services.backoff import Backoff
from vibey.domain.codexloop.services.codexloop_capacity import CodexloopCapacity
from vibey.domain.codexloop.services.interfaces.adaptive_wait_policy_interface import (
    AdaptiveWaitPolicyInterface,
)
from vibey.domain.codexloop.services.waiting_support import WaitingSupport


class AdaptiveWaitPolicy(AdaptiveWaitPolicyInterface):
    """Map a capacity state to the next probe instant."""

    def __init__(self, config: WaitConfig, *, rand: Callable[[], float] = random) -> None:
        self._config = config
        self._rand = rand

    def next_probe_at(
        self,
        state: CodexloopCapacity.CapacityState,
        now: datetime,
        attempt: int,
        deadline: datetime,
    ) -> datetime:
        match state:
            case Available():
                return now
            case AuthFailed():
                return deadline
            case ThrottleExhausted() as throttle:
                return WaitingSupport._clamp(
                    now + self._throttle_delay(throttle, attempt), now, deadline
                )
            case TransientBackendError():
                delay = self._capped_backoff(attempt, self._config.transient_ceiling)
                return WaitingSupport._clamp(now + delay, now, deadline)
            case WindowExhausted() as window:
                return WaitingSupport._clamp(
                    self._window_instant(window, now, attempt), now, deadline
                )
            case QuotaExhausted():
                delay = self._quota_delay(attempt)
                return WaitingSupport._clamp(now + delay, now, deadline)
            case _:  # pragma: no cover — match is exhaustive over CapacityState
                assert_never(state)

    def _throttle_delay(self, state: ThrottleExhausted, attempt: int) -> timedelta:
        ceiling = (
            self._config.aggressive_ceiling if state.aggressive else self._config.throttle_ceiling
        )
        delay = self._capped_backoff(attempt, ceiling)
        if state.retry_after is not None:
            # Retry-After is a minimum; add a small random delay so clients do not
            # wake together when the header is the binding wait (R2).
            retry_s = max(state.retry_after.total_seconds(), 0.0)
            spread_s = retry_s * self._config.jitter_ratio * self._rand()
            delay = max(delay, timedelta(seconds=retry_s + spread_s))
        return min(delay, ceiling)

    def _window_instant(self, state: WindowExhausted, now: datetime, attempt: int) -> datetime:
        if state.resets_at is None:
            return now + self._quota_delay(attempt)
        target = state.resets_at + self._config.grace
        interval_wake = now + self._config.window_probe_interval
        if target <= now:
            return interval_wake
        return min(target, interval_wake)

    def _quota_delay(self, attempt: int) -> timedelta:
        return self._capped_backoff(
            attempt,
            self._config.quota_probe_ceiling,
            base=self._config.quota_probe_base,
        )

    def _capped_backoff(
        self,
        attempt: int,
        ceiling: timedelta,
        *,
        base: timedelta | None = None,
    ) -> timedelta:
        return Backoff.backoff(
            attempt,
            base=self._config.backoff_base if base is None else base,
            ceiling=ceiling,
            jitter_ratio=self._config.jitter_ratio,
            rand=self._rand,
        )
