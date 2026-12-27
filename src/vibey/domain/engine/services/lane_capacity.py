# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools

from vibey.domain.engine.services.interfaces.lane_capacity_interface import LaneCapacityInterface
from vibey.domain.engine.services.lane_capacity_tuning import LaneCapacityTuning


class LaneCapacity(LaneCapacityInterface):
    """A surface lane's read concurrency chosen from its measured read latency (ADR-0047 section 4).

    Reads run concurrently up to a prefetch. It started as a fixed default, but sub-doctrine 8.g names
    lane capacity among the settings chosen from live evidence, so this rule derives it from the
    measured read latencies: additive increase while the 95th-percentile latency stays under a target,
    multiplicative decrease (halving) when it overshoots, and no change without enough evidence. The
    write queue's prefetch stays 1 -- FIFO writes are what make replay safe -- so it is never tuned.

    Pure: the samples come from the caller; nothing here reads a clock or a ledger.
    """

    @classmethod
    @functools.cache
    def lane_capacity(cls) -> LaneCapacityTuning:
        return LaneCapacityTuning()

    """The tuning under the default band. Stateless, so one instance serves."""
