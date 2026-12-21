# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.infrastructure.engine.services.interfaces.stream_redactor_interface import (
    StreamRedactorInterface,
)
from vibey.infrastructure.engine.services.wire_log import WireLog


class StreamRedactor(StreamRedactorInterface):
    """Releases streamed text only up to the last whitespace, so a redacted piece never
    cuts a credential in two. `flush` releases the remainder when the stream ends."""

    __slots__ = ("_held",)

    def __init__(self) -> None:
        self._held = ""

    def feed(self, text: str) -> str:
        """Adds `text`; returns the part now safe to emit (possibly empty)."""
        self._held += text
        cut = max(self._held.rfind(" "), self._held.rfind("\n"), self._held.rfind("\t")) + 1
        if cut == 0:
            return ""
        released, self._held = self._held[:cut], self._held[cut:]
        return WireLog._redacted_text(released)

    def flush(self) -> str:
        released, self._held = self._held, ""
        return WireLog._redacted_text(released)
