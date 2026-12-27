# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hashlib
import json
from dataclasses import dataclass

from vibey.domain.engine.services.interfaces.dead_letter_interface import DeadLetterInterface


@dataclass(frozen=True, slots=True)
class DeadLetter(DeadLetterInterface):
    """One message on a dead-letter queue, read without taking it off."""

    queue: str
    """The dead-letter queue it sits on."""

    origin_queue: str
    """The queue it was dead-lettered from: the first ``x-death`` entry's queue, or the
    dead-letter queue's name without its suffix when the broker recorded none."""

    reason: str
    """Why the broker dead-lettered it: ``rejected``, ``expired``, ``maxlen``,
    ``delivery_limit``; ``unknown`` when it recorded none."""

    body: str
    message_id: str | None = None
    first_death_at: str | None = None
    truncated: bool = False
    """True when the broker handed back only part of the body."""

    @property
    def identity(self) -> str:
        """The message's own id, or a digest of where it died, when, and what it said.

        Stable across reads, so parking is idempotent by identity: a second read of the
        same dead letter finds it parked and does nothing. Two messages with no id, the
        same body and the same first death are one identity -- the one collision this
        admits, and one a publisher avoids by setting ``message_id`` (vibey's does).
        """
        if self.message_id:
            return f"id:{self.message_id}"
        text = f"{self.origin_queue}\n{self.first_death_at or ''}\n{self.body}"
        return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()

    def payload_object(self) -> dict[str, object] | None:
        """The body as a JSON object, or None when it is not one -- or was cut short,
        which is never replayed as though it were whole."""
        if self.truncated:
            return None
        try:
            value = json.loads(self.body)
        except ValueError:
            return None
        return value if isinstance(value, dict) else None
