# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from datetime import timedelta
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.services.capacity_signal_classifier import CapacitySignalClassifier
from vibey.domain.engine.services.interfaces.failover_interface import FailoverInterface
from vibey.domain.engine.services.probe_verdict_reader import ProbeVerdictReader

if TYPE_CHECKING:
    from vibey.domain.engine.services.failover_policy import FailoverPolicy


class Failover(FailoverInterface):
    """Failover to the sovereign engine, and handback after a recorded probe (ADR-0070).

    When a paid engine -- a vibey BUILD engine, or the driver itself (the Claude Code
    session steering the work) -- runs out of capacity, the work continues on the
    sovereign engine at ULTRA effort instead of waiting. When the paid engine answers
    again, the work goes back to it. This module is the pure half of both directions:

    - **Classify.** Claude Code's `StopFailure` hook names the error type
      (code.claude.com/docs/en/hooks#stopfailure). `rate_limit` is a window that
      reopens -- `WindowExhausted`; `billing_error` is a credits balance --
      `CreditsExhausted`, which has no `resets_at` and never gains one. Every other type
      is not a capacity rejection and plans no failover.
    - **Plan.** A capacity rejection plans a failover to the configured target at the
      configured effort, with the earliest time a probe may run. A window's stated
      `resets_at` only *schedules* that probe; nothing in it hands anything back.
    - **Project.** The failover's state is read from its own records, never held
      elsewhere: the latest failover, and the probes and handbacks recorded after it.
      Only trusted records count.
    - **Hand back only on evidence (sub-doctrine 10.f).** A handback is allowed only when
      a successful probe is recorded after the latest failover. A clock reaching
      `resets_at` is not evidence that the paid engine answers.
    """

    DEFAULT_TARGET_ENGINE: Final = "gptossloop"

    DEFAULT_PROBE_INTERVAL: Final = timedelta(minutes=30)

    @classmethod
    @functools.cache
    def failover_policy(cls) -> FailoverPolicy:
        from vibey.domain.engine.services.failover_policy import FailoverPolicy

        return FailoverPolicy()

    @classmethod
    @functools.cache
    def probe_verdicts(cls) -> ProbeVerdictReader:
        return ProbeVerdictReader()

    @classmethod
    @functools.cache
    def capacity_signals(cls) -> CapacitySignalClassifier:
        return CapacitySignalClassifier()
