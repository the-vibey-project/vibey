# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RouteCandidate:
    engine_id: str
    weight: int

    def __post_init__(self) -> None:
        if not self.engine_id:
            raise ValueError("RouteCandidate.engine_id must not be empty")
        if self.weight < 0:
            raise ValueError(f"RouteCandidate.weight must be at least 0, got {self.weight}")
