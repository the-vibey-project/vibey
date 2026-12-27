# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seams that record how long each request to a local model took, and report it.

The sovereign review either answered in minutes or gave no verdict after two and a half
hours, and its per-request deadline was scaled from rates measured on the operator's host,
not on the runner that serves the model. Nothing recorded what each request actually sent,
how long it was given, how long it took, or what the model's own counters said. These
declare the log a review writes those facts into -- one entry per request attempt, and one
per slot probe -- and the read-only report that turns a set of outcome records into the
rates a runner was observed to sustain. `vibey.infrastructure.gh.services.review_timings` supplies all of them.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class RequestLogInterface(Protocol):
    """Every request one review made of a local model, in the order it made them."""

    def part(self, index: int, count: int) -> None:
        """Requests from here on are for part `index` of `count`; the attempt count starts
        again. A review that is not chunked is part 1 of 1."""
        ...

    def attempt(self) -> int:
        """Start the next attempt of the current part, and return its number, from 1."""
        ...

    def open(self, kind: str, **fields: Any) -> int:
        """Record that a request of `kind` (`request`, or `slot_probe` for the one-token
        request that waits for the model to come free) has started, with `fields`; stamped
        with the current part and attempt and the seconds since the review began. Returns
        the entry's index, for `close`. Until closed, the entry says it is unfinished."""
        ...

    def close(self, index: int, **fields: Any) -> None:
        """Record that the request at `index` has ended, with `fields` and the seconds it
        took."""
        ...

    def entries(self) -> list[dict[str, Any]]:
        """Every entry so far, as JSON-ready dictionaries, oldest first."""
        ...

    def figures(self, body: object) -> dict[str, Any] | None:
        """Ollama's own counters from a reply body -- tokens read and written, and the
        nanosecond durations, as seconds -- with the rates they imply; None when `body` is
        not a reply. Never raises on a malformed body."""
        ...
