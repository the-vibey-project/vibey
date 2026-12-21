# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.infrastructure.engine.models.reach_verdict import ReachVerdict


@dataclass(frozen=True, slots=True)
class PasswordlessReachFinding:
    verdict: ReachVerdict
    detail: str
