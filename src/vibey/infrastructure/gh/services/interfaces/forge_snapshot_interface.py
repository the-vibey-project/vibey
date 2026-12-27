# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ForgeSnapshotInterface(Protocol):
    """Runs one capture of a forge into a store and accounts for every artifact class."""

    def capture(
        self, *, classes: Sequence[str] | None = ..., since: str | None = ...
    ) -> Mapping[str, Any]:
        """Capture the selected classes, write the manifest, and return it.

        `classes` names forge-neutral classes; `None` is every class this snapshot supports.
        `since` is an ISO 8601 moment, `"resume"` for the resume point the last manifest
        recorded, or `None` for a full capture. Raises `ValueError` for an unknown class, an
        empty selection or an unreadable moment, before anything is read or written.
        """
        ...
