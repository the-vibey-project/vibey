# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class EventKindParserInterface(Protocol):
    """Reads the stored text of an event's kind."""

    def parse(self, raw: str) -> Any:
        """The known member, or the unrecognized text preserved. Never raises."""
        ...
