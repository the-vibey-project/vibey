# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MachineLoad:
    """The machine's load averages and core count when a run was asked for or started."""

    load1: float
    load5: float
    load15: float
    cpu_count: int | None

    def __post_init__(self) -> None:
        for name in ("load1", "load5", "load15"):
            if not getattr(self, name) >= 0:  # also refuses NaN
                raise ValueError(f"{name} must be at least 0, got {getattr(self, name)!r}")
