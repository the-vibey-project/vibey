# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import IntEnum


class Effort(IntEnum):
    TRIVIAL = 0
    LOW = 1
    STANDARD = 2
    HIGH = 3
    MAX = 4
    # Effort without a ceiling (ADR-0063): chosen, never escalated into. No ladder,
    # triage rule or phase base reaches it; an engine runs it with no turn limit.
    ULTRA = 5
