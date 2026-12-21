# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class SessionRecord:
    """One ACP session as the hub keeps it: `updated_at` is when its newest event was
    recorded (when it was created, before any), `title` its newest title event's and `closed`
    whether its newest event is a close."""

    session_id: str
    cwd: str
    title: str | None
    updated_at: datetime
    closed: bool
