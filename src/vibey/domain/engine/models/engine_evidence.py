# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What an engine has measurably done: the input to the evidence factor (8.g)."""

from dataclasses import dataclass

from vibey.domain.engine.models.engine_id import EngineId


@dataclass(frozen=True, slots=True)
class EngineEvidence:
    engine_id: EngineId
    successes: int
    failures: int
    median_latency_s: float | None

    def __post_init__(self) -> None:
        for name, count in (("successes", self.successes), ("failures", self.failures)):
            if count < 0:
                raise ValueError(f"{name} must not be negative")
        if self.median_latency_s is not None and self.median_latency_s <= 0:
            raise ValueError("median_latency_s must be positive when it is given")

    @property
    def samples(self) -> int:
        return self.successes + self.failures

    @property
    def success_rate(self) -> float | None:
        return self.successes / self.samples if self.samples else None
