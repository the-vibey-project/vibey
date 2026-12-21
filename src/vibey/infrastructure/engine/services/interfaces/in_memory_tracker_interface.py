# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The in-memory tracker seam.

Mirrors `vibey/infrastructure/tracker/in_memory.py` (ADR-0016). Interfaces
declare; they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.issue_tracker_port_interface import (
    IssueTrackerPortInterface,
)


@runtime_checkable
class InMemoryTrackerInterface(IssueTrackerPortInterface, Protocol):
    """The in-memory implementation of the Tracker port."""
