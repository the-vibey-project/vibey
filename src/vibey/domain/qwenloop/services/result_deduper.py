# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hashlib

from vibey.domain.qwenloop.services.context_economy import ContextEconomy
from vibey.domain.qwenloop.services.interfaces.result_deduper_interface import (
    ResultDeduperInterface,
)
from vibey.domain.qwenloop.services.stall_detector import StallDetector


class ResultDeduper(ResultDeduperInterface):
    """Notices a read-only call asked twice with the same answer both times."""

    def __init__(self) -> None:
        self._seen: dict[str, tuple[int, str]] = {}

    def check(self, name: str, arguments: object, text: str, turn: int) -> str | None:
        """A short note when this call, made before, answered exactly the same; else None."""
        bare = ContextEconomy.tool_name(name)
        if bare not in ContextEconomy._READ_ONLY:
            return None
        key = StallDetector.call_signature(bare, arguments)
        digest = hashlib.sha256(text.encode()).hexdigest()
        previous = self._seen.get(key)
        if previous is not None and previous[1] == digest:
            return f"[same result as turn {previous[0]}: nothing has changed since]"
        self._seen[key] = (turn, digest)
        return None

    def note_call(self, name: str) -> None:
        """A call that can change files makes every earlier read stale."""
        if ContextEconomy.tool_name(name) in ContextEconomy._MUTATING:
            self._seen.clear()
