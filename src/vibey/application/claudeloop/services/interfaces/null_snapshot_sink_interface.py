# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_NullSnapshotSink` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class NullSnapshotSinkInterface(Protocol):
    def emit(
        self, reason: Any, *, context: dict[str, Any] | None = ..., bundle: bool | None = ...
    ) -> None: ...
