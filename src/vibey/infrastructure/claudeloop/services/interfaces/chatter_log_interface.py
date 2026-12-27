# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ChatterLog` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ChatterLogInterface(Protocol):
    @staticmethod
    def chatter_payload(
        text: str, *, mode: str, extra: dict[str, Any] | None = ...
    ) -> dict[str, Any] | None:
        """Build a chatter payload for the given mode, or None when off."""
        ...

    @staticmethod
    def summarize_tool(name: str, raw: object, *, mode: str) -> dict[str, Any] | None: ...
