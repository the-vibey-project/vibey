# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What skipping DESIGN would stop."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DesignSkipReport:
    unfinished_jobs: int
    open_gates: int
    running_jobs: int
