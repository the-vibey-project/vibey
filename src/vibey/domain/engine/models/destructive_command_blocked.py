# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.blocked_match import BlockedMatch


class DestructiveCommandBlocked(Exception):
    def __init__(self, match: BlockedMatch) -> None:
        super().__init__(
            f"Blocked destructive command [{match.rule_id}]: "
            f"'{match.command}' ({match.description})"
        )
        self.match = match
