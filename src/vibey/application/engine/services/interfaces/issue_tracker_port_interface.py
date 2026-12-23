# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The Issue Tracker port seam (ADR-0042)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class IssueTrackerPortInterface(Protocol):
    """Common protocol for sovereign and paid ticket managers."""

    async def create_ticket(
        self, title: str, description: str, *, idempotency_key: str | None = None
    ) -> str:
        """Create a new issue/ticket and return its identifier.

        With a key, a repeat of the same key returns the first ticket's id and creates nothing
        more.
        """
        ...

    async def get_ticket_status(self, ticket_id: str) -> str:
        """Query the current state/status of a ticket."""
        ...
