# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class TimingsReportInterface(Protocol):
    """The observed request timings of a set of outcome records, grouped by model and runner."""

    def as_json(self) -> dict[str, Any]:
        """The whole report, every group and every file skipped, for a program."""
        ...

    def render(self) -> str:
        """The report for a person: what was read, and when, first."""
        ...
