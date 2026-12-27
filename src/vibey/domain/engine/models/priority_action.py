# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class PriorityAction(StrEnum):
    BUMP = "bump"
    UNBUMP = "unbump"
    ENQUEUE = "enqueue"
    """Enqueue a job already bumped (contract item 7). Bumping or re-enqueueing a job
    that has already finished is a recorded no-op, the way a plain re-enqueue is."""
