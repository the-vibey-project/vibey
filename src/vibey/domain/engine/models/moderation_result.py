# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.moderation_verdict import ModerationVerdict


@dataclass(frozen=True, slots=True)
class ModerationResult:
    verdict: ModerationVerdict
    reason: str = ""
