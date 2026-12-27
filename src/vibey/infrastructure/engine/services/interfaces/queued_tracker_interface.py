# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The tracker port, queued."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.issue_tracker_port_interface import (
    IssueTrackerPortInterface,
)


@runtime_checkable
class QueuedTrackerInterface(IssueTrackerPortInterface, Protocol):
    """The port, carried by the surface's lane."""
