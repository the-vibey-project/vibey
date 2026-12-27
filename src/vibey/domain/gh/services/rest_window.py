# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.gh.services.interfaces.rest_window_interface import RestWindowInterface


@dataclass(frozen=True)
class RestWindow(RestWindowInterface):
    """One Sabbath: when it opened, when it resumes, and whether sundown was computed or
    declared. Satisfies `RestWindowInterface` by shape (a frozen dataclass cannot inherit a
    protocol's read-only properties)."""

    opened: datetime
    resumes: datetime
    computed: bool
    basis: str

    def contains(self, at: datetime) -> bool:
        return self.opened <= at < self.resumes

    def report(self) -> str:
        return (
            "held for the Sabbath (sub-doctrine 8.i): the window opened "
            f"{self.opened.isoformat()} and resumes {self.resumes.isoformat()} ({self.basis});"
            " nothing merges or ships until then"
        )

    def summary(self) -> str:
        return (
            "## Held for the Sabbath\n\n"
            "Sub-doctrine 8.i: nothing writes, merges, tests or ships code from sundown Friday"
            " to sundown Saturday.\n\n"
            f"- Window opened: `{self.opened.isoformat()}`\n"
            f"- Resumes: `{self.resumes.isoformat()}`\n"
            f"- Sundown: {self.basis}\n"
            "- Nothing was merged, shipped, labelled or commented on. This run is paused,"
            " not failed (10.f); the heartbeat re-fires held work when the window closes.\n"
        )
