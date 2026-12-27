# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam over where a run's capability document lives (SP-LOOPS Phase 4, Task 2; R1, R14)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.capabilities.runners.services.interfaces.snapshot_document_interface import (
        SnapshotDocumentInterface,
    )


@runtime_checkable
class SnapshotDocumentStoreInterface(Protocol):
    def write(self, document: SnapshotDocumentInterface, folder: Path) -> Path:
        """Writes `document` once, mode 0600, as `capabilities.json` in `folder` (the run's own
        0700 folder), never through a symlink and never over an existing file. Returns its
        path. Raises `SnapshotDocumentError` when it cannot be written."""
        ...

    def rewrite(self, document: SnapshotDocumentInterface, folder: Path) -> Path:
        """Replaces the document in `folder` with `document` in one step (SP-LOOPS Phase 6): the
        new one is written as a new 0600 file beside it, never through a symlink, then renamed
        over it, so a reader sees the old document or the new one, never part of either. Returns
        its path. Raises `SnapshotDocumentError` when it cannot be rewritten; the old document
        is then left as it was, and nothing staged is left behind by a failed rename."""
        ...

    def read(self, path: Path) -> SnapshotDocumentInterface:
        """The document at `path`, read strictly. Raises `SnapshotDocumentError` when its folder
        is not a folder this user owns with no group or other mode bit, when the document is not
        a regular 0600 file, when it is larger than 4 MiB (refused before it is read), when it
        cannot be read as UTF-8, or when its content is refused
        (`SnapshotDocumentInterface.from_json`)."""
        ...
