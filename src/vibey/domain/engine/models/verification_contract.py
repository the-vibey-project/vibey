# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class VerificationContract:
    health_endpoint: str = "/health"
    smoke_tests: Sequence[str] = ()
    bake_window_seconds: int = 60
