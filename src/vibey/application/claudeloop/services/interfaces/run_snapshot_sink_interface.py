# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class RunSnapshotSinkInterface(Protocol):
    """Write handoff snapshots and publish path+digest on the state bus."""

    def emit(
        self, reason: Any, *, context: dict[str, Any] | None = ..., bundle: bool | None = ...
    ) -> Any | None: ...
