# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import re
from datetime import datetime, timedelta

from vibey.domain.claudeloop.models.credits_exhausted import CreditsExhausted
from vibey.domain.claudeloop.models.progress_wait_config import ProgressWaitConfig
from vibey.domain.claudeloop.models.wait_policy_config import WaitPolicyConfig
from vibey.domain.claudeloop.models.window_exhausted import WindowExhausted
from vibey.domain.claudeloop.services.capacity_support import CapacitySupport
from vibey.domain.claudeloop.services.interfaces.waiting_interface import WaitingInterface


class Waiting(WaitingInterface):
    """Adaptive wait policy — decides the next probe instant, never a blind sleep.

    This replaces the `time.sleep(wait_seconds)` calls in the legacy script
    (legacy/claude_autoresume.py:505,667) with a policy that can notice a mid-wait
    credit top-up or an overage lift instead of blocking until a fixed deadline. See
    docs/architecture/decisions/0004-adaptive-waiting-with-probes-not-sleep.md.
    """

    @classmethod
    @functools.cache
    def default_wait_policy_config(cls) -> WaitPolicyConfig:
        return WaitPolicyConfig()

    @staticmethod
    def next_probe_instant(
        state: CapacitySupport.CapacityState,
        *,
        now: datetime,
        started_waiting_at: datetime,
        probe_count: int,
        config: WaitPolicyConfig | None = None,
    ) -> datetime:
        """Compute the next instant a probe should run. Never returns an instant in the
        past relative to `now`, and — when `config.max_wait` is set — never proposes an
        instant beyond `started_waiting_at + config.max_wait` (callers must treat that as
        "give up", not "wait longer")."""
        if config is None:
            config = Waiting.default_wait_policy_config()
        if isinstance(state, CreditsExhausted):
            # Compute the exponent in float seconds and clamp to the ceiling *before*
            # constructing a timedelta — an unclamped exponential can overflow
            # timedelta's max magnitude (~2.7e6 years) well within realistic probe counts.
            ceiling_seconds = config.credits_probe_ceiling.total_seconds()
            interval_seconds = config.credits_probe_interval.total_seconds()
            backoff_seconds = min(
                interval_seconds * (config.credits_backoff_factor**probe_count), ceiling_seconds
            )
            candidate = now + timedelta(seconds=backoff_seconds)
        elif isinstance(state, WindowExhausted) and state.resets_at is not None:
            by_reset = state.resets_at + config.reset_grace
            by_interval = now + config.window_probe_interval
            candidate = min(by_reset, by_interval)
        else:
            candidate = now + config.window_probe_interval

        if candidate < now:  # pragma: no cover — unreachable: all config intervals are
            candidate = now  # validated positive in __post_init__, so every branch above
            # already yields candidate >= now. Kept as a defensive invariant guard.

        if config.max_wait is not None:
            deadline = started_waiting_at + config.max_wait
            if candidate > deadline:
                candidate = deadline

        return candidate

    @staticmethod
    def wait_exceeded(
        *, started_waiting_at: datetime, now: datetime, config: WaitPolicyConfig
    ) -> bool:
        """Whether the configured max_wait budget has been consumed and the run loop
        should give up rather than schedule another probe."""
        if config.max_wait is None:
            return False
        return now - started_waiting_at >= config.max_wait

    _WAIT_ONLY_RE = re.compile(
        r"(?i)\b(wait|waiting|pending|poll|sleep|in[- ]progress|still running)\b"
    )

    @classmethod
    @functools.cache
    def default_progress_wait_config(cls) -> ProgressWaitConfig:
        return ProgressWaitConfig()

    @staticmethod
    def is_wait_only_remaining_work(remaining_work: tuple[str, ...]) -> bool:
        """True when every remaining_work item looks like wait/poll language (or empty)."""
        if not remaining_work:
            return True
        return all(Waiting._WAIT_ONLY_RE.search(item) is not None for item in remaining_work)

    @staticmethod
    def next_progress_wait_instant(
        *,
        now: datetime,
        streak: int,
        config: ProgressWaitConfig | None = None,
    ) -> datetime:
        """Exponential backoff between wait-only Continues with an unchanged tree."""
        if config is None:
            config = Waiting.default_progress_wait_config()
        if streak < 0:
            raise ValueError("streak must be >= 0")
        ceiling = config.ceiling_seconds
        initial = config.initial_seconds
        seconds = min(initial * (config.factor**streak), ceiling)
        return now + timedelta(seconds=seconds)
