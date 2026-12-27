# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.blocked_match import BlockedMatch
from vibey.domain.engine.models.command_severity import CommandSeverity
from vibey.domain.engine.services.interfaces.command_verdict_interface import (
    CommandVerdictInterface,
)


@dataclass(slots=True, frozen=True)
class CommandVerdict(CommandVerdictInterface):
    """What `CommandClassifier.classify` decides about one command line."""

    command: str
    allowed: bool
    rule_id: str | None = None
    severity: CommandSeverity | None = None
    description: str | None = None

    def blocked_match(self) -> BlockedMatch | None:
        """The verdict as the original guard's `BlockedMatch`, or None when allowed."""
        if self.allowed or self.rule_id is None or self.description is None:
            return None
        return BlockedMatch(
            command=self.command, rule_id=self.rule_id, description=self.description
        )
