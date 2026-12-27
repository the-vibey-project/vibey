# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class Effort(StrEnum):
    """Bounded execution policies for autonomous runs.

    EXTREME has ULTRA's budget, but is explicitly finite: the runner still stops when
    the plan reaches its stabilization verdict or the turn budget is exhausted.
    """

    STANDARD = "standard"
    ULTRA = "ultra"
    EXTREME = "extreme"

    @property
    def default_max_turns(self) -> int:
        return 40 if self is Effort.STANDARD else 120

    @classmethod
    def parse(cls, value: str) -> "Effort":
        try:
            return cls(value.strip().lower())
        except ValueError as exc:
            allowed = ", ".join(item.value for item in cls)
            raise ValueError(f"unknown effort {value!r}; expected one of: {allowed}") from exc
