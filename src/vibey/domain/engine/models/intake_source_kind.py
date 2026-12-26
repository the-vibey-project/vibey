# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class IntakeSourceKind(StrEnum):
    """The discovery sources of runbook 21, reduced to what the intake distinguishes."""

    FORGE_ISSUE = "forge-issue"
    HELP_WANTED = "help-wanted"
    BOUNTY = "bounty"
    PROPOSAL = "proposal"
    OTHER = "other"
