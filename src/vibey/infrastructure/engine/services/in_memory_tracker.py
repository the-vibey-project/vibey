# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory Issue Tracker implementation of the Tracker port (ADR-0042)."""

from __future__ import annotations

from vibey.application.engine.services.interfaces.issue_tracker_port_interface import (
    IssueTrackerPortInterface,
)
from vibey.infrastructure.engine.services.interfaces.in_memory_tracker_interface import (
    InMemoryTrackerInterface,
)


class InMemoryTracker(InMemoryTrackerInterface, IssueTrackerPortInterface):
    """Faked ticket store for testing and unconfigured local runs."""

    def __init__(self) -> None:
        self.tickets: dict[str, dict[str, str]] = {}
        self._by_key: dict[str, str] = {}

    async def create_ticket(
        self, title: str, description: str, *, idempotency_key: str | None = None
    ) -> str:
        if idempotency_key is not None and idempotency_key in self._by_key:
            return self._by_key[idempotency_key]
        ticket_id = f"TICKET-{len(self.tickets) + 1}"
        self.tickets[ticket_id] = {
            "title": title,
            "description": description,
            "status": "open",
        }
        if idempotency_key is not None:
            self._by_key[idempotency_key] = ticket_id
        return ticket_id

    async def get_ticket_status(self, ticket_id: str) -> str:
        if ticket_id not in self.tickets:
            raise KeyError(f"ticket {ticket_id!r} not found")
        return self.tickets[ticket_id]["status"]
