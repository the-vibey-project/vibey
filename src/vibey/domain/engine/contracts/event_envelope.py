# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class EventEnvelope(StrEnum):
    """How a runner shapes one line of its events.jsonl."""

    TYPE = "type"
    """A top-level `"type"` key, the fields beside it."""
    EVENT_TYPE_PAYLOAD = "event_type+payload"
    """`{"event_type": ..., "payload": {...}}`."""
    EVENT_TYPE = "event_type"
    """A top-level `"event_type"` key, the fields beside it, and no payload wrapper."""
