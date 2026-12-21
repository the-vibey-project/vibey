# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.state_as_of import StateAsOf


@runtime_checkable
class SnapshotQueryInterface(Protocol):
    """Reads a snapshot back in time. Read-only: it appends nothing and asks no forge."""

    def state(self, forge_class: str, native_id: str, as_of: str) -> StateAsOf:
        """The latest record of the object with `captured_at` at or before `as_of`.

        Raises `ValueError` for a moment that is not ISO 8601 and `SnapshotStoreError` for a
        class file that fails its seals, before any answer is given.
        """
        ...

    def issue(self, number: int, as_of: str) -> StateAsOf:
        """The same for the issue with this number, which is not its native id."""
        ...
