# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True, slots=True)
class WaitConfig:
    """Cadence knobs for :class:`AdaptiveWaitPolicy`.

    Defaults match the waiting table: throttle 60s, aggressive 300s, transient
    120s, unknown-window / quota probe 120s → 600s.
    """

    grace: timedelta = timedelta(seconds=2)
    window_probe_interval: timedelta = timedelta(seconds=60)
    quota_probe_base: timedelta = timedelta(seconds=120)
    quota_probe_ceiling: timedelta = timedelta(seconds=600)
    throttle_ceiling: timedelta = timedelta(seconds=60)
    aggressive_ceiling: timedelta = timedelta(seconds=300)
    transient_ceiling: timedelta = timedelta(seconds=120)
    jitter_ratio: float = 0.1
    backoff_base: timedelta = timedelta(seconds=1)
