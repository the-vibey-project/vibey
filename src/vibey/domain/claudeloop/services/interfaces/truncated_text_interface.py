# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TruncatedText` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class TruncatedTextInterface(Protocol):
    @staticmethod
    def truncate_chatter(value: str, *, cap_bytes: int = ...) -> TruncatedTextInterface: ...

    @staticmethod
    def chatter_event_payload(
        text: str, *, mode: str, extra: dict[str, Any] | None = ...
    ) -> dict[str, Any] | None:
        """Build a chatter.* event payload, or None when mode is off."""
        ...
