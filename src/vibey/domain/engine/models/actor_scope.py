# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class ActorScope(StrEnum):
    """Which of the ledger's two "who" columns an actor label names."""

    ENGINE = "engine"
    """`event.engine_id` equals the name."""
    SELF = "self"
    """`event.engine_id IS NULL`: vibey wrote the event on its own account."""
    PROVENANCE = "provenance"
    """`event.provenance` equals the name."""
