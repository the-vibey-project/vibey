# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RunSupersede:
    key: str
    attempt: int

    def __post_init__(self) -> None:
        if not self.key:
            raise ValueError("RunSupersede.key must not be empty")
        if self.attempt < 0:
            raise ValueError(f"RunSupersede.attempt must be at least 0, got {self.attempt}")
