# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.break_model import BreakModel


@runtime_checkable
class SnapshotVerifierInterface(Protocol):
    """Walks a snapshot directory and reports every way it no longer matches itself."""

    def verify(self) -> tuple[BreakModel, ...]:
        """Check every class file and the manifest, reading nothing from the forge.

        Reports the first break in each file, and the manifest-level breaks (a missing or
        foreign manifest, a head that does not match, a file the manifest names and does not
        have, a file it does not name). An empty tuple is a snapshot that is intact. Never
        raises for what is in the directory: a thing it cannot read is a `Break`.
        """
        ...
