# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.infrastructure.engine.models.auth_verdict import AuthVerdict


@dataclass(frozen=True, slots=True)
class LocalAuthFinding:
    verdict: AuthVerdict
    detail: str
