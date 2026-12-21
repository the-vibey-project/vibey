# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class RecoveryPolicy:
    progressive_exposure: str
    auto_rollback_on_health_failure: bool = True
    max_rollback_attempts: int = 2
