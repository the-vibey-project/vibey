# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory Bus implementation of the service-bus port (ADR-0042).

It also answers the reaper's reads (ADR-0056) with the RabbitMQ adapter's semantics, so
the reaper is tested end to end without a broker -- CI has none (ADR-0056 says so):

- consuming acknowledges on take, so no delivery is ever held: unacked is always 0;
- `reject` dead-letters the head message the way `basic.reject(requeue=false)` does --
  to `<queue>.dlq` when the queue was declared with one, and nowhere when it was not;
- a peek returns every message it reads to its place;
- a policy is kept as written, and read back from what was kept.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class InMemoryMessage:
    """One message and what a broker would know about it."""

    payload: dict[str, object]
    published_at: datetime
    message_id: str
    died_on: str | None = None
    reason: str | None = None
