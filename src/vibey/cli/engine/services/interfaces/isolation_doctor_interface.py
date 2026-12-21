# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract behind `vibey doctor`'s isolation section (ADR-0016; interfaces declare)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class IsolationDoctorInterface(Protocol):
    """`vibey doctor`'s isolation section: is `[isolation]` in force, and can it work here."""

    def doctor_lines(self) -> tuple[list[str], bool]:
        """The section's lines, and whether it passed (False only for container isolation that
        would not start or would not hold: the worker would refuse to start, or a job would
        have a route out)."""
        ...
