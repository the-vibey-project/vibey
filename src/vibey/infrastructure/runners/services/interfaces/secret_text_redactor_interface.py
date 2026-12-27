# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SecretTextRedactorInterface(Protocol):
    """Replaces every credential-shaped run in a piece of text with the redaction marker.

    Pure: no I/O. The result does not depend on the order the credential shapes are
    tried in, redacting it again changes nothing, and time and memory are linear in the
    length of the text.
    """

    def redact(self, text: str) -> str:
        """The text with every credential-shaped run replaced by one marker."""
        ...

    def spans(self, text: str) -> list[tuple[int, int]]:
        """The sorted, non-overlapping `(start, stop)` runs `redact` replaces, one per marker."""
        ...
