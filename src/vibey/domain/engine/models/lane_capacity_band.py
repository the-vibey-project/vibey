# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LaneCapacityBand:
    """How far, and from how much evidence, a lane's read prefetch may move."""

    min_prefetch: int = 1
    max_prefetch: int = 256
    target_p95_seconds: float = 0.050
    step: int = 8
    min_samples: int = 50

    def __post_init__(self) -> None:
        if self.min_prefetch < 1:
            raise ValueError(f"min_prefetch must be at least 1, got {self.min_prefetch}")
        if self.max_prefetch < self.min_prefetch:
            raise ValueError(
                f"max_prefetch {self.max_prefetch} must not be below min_prefetch "
                f"{self.min_prefetch}"
            )
        if self.target_p95_seconds <= 0:
            raise ValueError(f"target_p95_seconds must be positive, got {self.target_p95_seconds}")
        if self.step < 1:
            raise ValueError(f"step must be at least 1, got {self.step}")
        if self.min_samples < 1:
            raise ValueError(f"min_samples must be at least 1, got {self.min_samples}")
