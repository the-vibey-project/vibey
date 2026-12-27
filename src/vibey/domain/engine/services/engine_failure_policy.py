# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime, timedelta

from vibey.domain.engine.services.circuit import Circuit
from vibey.domain.engine.services.interfaces.engine_failure_policy_interface import (
    EngineFailurePolicyInterface,
)


@dataclass(frozen=True, slots=True)
class EngineFailurePolicy(EngineFailurePolicyInterface):
    """When ENGINE-class failures open a circuit and when it is probed again.

    Declared by ``EngineFailurePolicyInterface``. Opening without a probe time
    would be a one-way door because an open engine cannot be selected to prove
    it has recovered.
    """

    threshold: int = Circuit.ENGINE_FAILURE_THRESHOLD
    probe_base: timedelta = Circuit.ENGINE_FAILURE_PROBE_BASE
    probe_cap: timedelta = Circuit.ENGINE_FAILURE_PROBE_CAP

    def __post_init__(self) -> None:
        if isinstance(self.threshold, bool) or self.threshold < 1:
            raise ValueError("an engine-failure threshold is a whole number of at least 1")
        if self.probe_base <= timedelta(0):
            raise ValueError("an engine-failure probe delay must be positive")
        if self.probe_cap < self.probe_base:
            raise ValueError("an engine-failure probe cap cannot be below its base delay")

    def trips(self, consecutive_failures: int) -> bool:
        """Whether the consecutive-failure count has reached the threshold."""
        return consecutive_failures >= self.threshold

    def probe_at(self, *, now: datetime, consecutive_failures: int) -> datetime:
        """Return the next probe time, exponentially backed off and capped."""
        attempt = max(consecutive_failures - self.threshold, 0)
        return now + Circuit._backoff(attempt, base=self.probe_base, cap=self.probe_cap)
