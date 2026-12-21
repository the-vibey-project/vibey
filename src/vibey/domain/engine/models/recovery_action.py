# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.recovery_action_type import RecoveryActionType


@dataclass(slots=True, frozen=True)
class RecoveryAction:
    action_type: RecoveryActionType
    target_revision_or_slot: str
    initiated_reason: str
    max_attempts: int = 2
