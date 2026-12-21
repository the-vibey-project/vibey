# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HandoffMarker` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class HandoffMarkerInterface(Protocol):
    def to_dict(self) -> dict[str, Any]: ...

    def to_json(self) -> str: ...

    def named_artifacts(self) -> tuple[str, ...]:
        """Paths this marker claims exist -- what a reader is entitled to open."""
        ...

    @staticmethod
    def parse_marker(payload: str) -> HandoffMarkerInterface: ...
