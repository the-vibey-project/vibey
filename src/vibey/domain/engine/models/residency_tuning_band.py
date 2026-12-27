# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ResidencyTuningBand:
    """How far, and from how much evidence, the bounds may move."""

    min_samples: int = 5
    wait_per_load: float = 20.0
    """Waiting up to this many loads' worth before forcing a switch."""
    wait_floor_seconds: float = 120.0
    wait_ceiling_seconds: float = 3600.0
    hold_ceiling_runs: int = 10

    def __post_init__(self) -> None:
        if self.min_samples < 1:
            raise ValueError(f"min_samples must be at least 1, got {self.min_samples}")
        if self.wait_per_load <= 0:
            raise ValueError(f"wait_per_load must be positive, got {self.wait_per_load}")
        if self.wait_floor_seconds <= 0:
            raise ValueError(f"wait_floor_seconds must be positive, got {self.wait_floor_seconds}")
        if self.wait_floor_seconds > self.wait_ceiling_seconds:
            raise ValueError(
                f"wait_floor_seconds {self.wait_floor_seconds} must not exceed "
                f"wait_ceiling_seconds {self.wait_ceiling_seconds}"
            )
        if self.hold_ceiling_runs < 1:
            raise ValueError(f"hold_ceiling_runs must be at least 1, got {self.hold_ceiling_runs}")
