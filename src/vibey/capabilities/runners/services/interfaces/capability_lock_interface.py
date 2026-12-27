# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam over the marketplace lock (SP-LOOPS Task 5)."""

from __future__ import annotations

from collections.abc import Collection, Sequence
from contextlib import AbstractContextManager
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.capabilities.runners.models.lock_entry import LockEntry
    from vibey.capabilities.runners.models.tree_record import TreeRecord


@runtime_checkable
class CapabilityLockInterface(Protocol):
    def digest_tree(self, root: Path, within: Sequence[PurePosixPath] | None = ...) -> str:
        """`sha256:<hex>` over every path under `root` (sorted, relative; only the root's own
        `.git` excluded) with each file's content digest, each symlink's target text (never
        followed) and each folder's presence. Independent of listing order. With `within`, only
        those relative paths, what is below them and the folders above them, and never Python
        bytecode (`__pycache__`, `*.pyc`, `*.pyo`). Raises `LockError` for a tree that cannot be
        locked (a FIFO or device, too many entries, `root` not a folder, a `within` path that
        leaves it) and `OSError` when the file system refuses a look or a read -- the same on
        every Python."""
        ...

    def tree_records(
        self, root: Path, within: Sequence[PurePosixPath] | None = ...
    ) -> tuple[TreeRecord, ...]:
        """The records `digest_tree(root, within)` hashes, sorted by path: one per folder, file
        and symlink it covers. Raises as `digest_tree` does."""
        ...

    def digest_records(self, records: Sequence[TreeRecord]) -> str:
        """`sha256:<hex>` over `records` in any order: `digest_tree(root)` is
        `digest_records(tree_records(root))`."""
        ...

    def write(self, path: Path, entries: Sequence[LockEntry]) -> None:
        """Replaces `path` atomically (a temporary file beside it, fsynced, renamed over it)
        with mode 0600. Raises `LockError`, writing nothing, for a malformed entry; on any
        failure the previous lock is left as it was and no temporary file remains."""
        ...

    def exclusive(self, path: Path) -> AbstractContextManager[None]:
        """Holds the lock file's own sidecar lock for the `with` block (re-entrant within this
        instance, so `update` inside it does not wait on itself): for a caller that must change
        more than the file under one hold. Raises `LockError` after a bounded wait for another
        holder."""
        ...

    def update(
        self, path: Path, put: Sequence[LockEntry] = ..., drop: Collection[str] = ...
    ) -> tuple[LockEntry, ...]:
        """Reads `path`, replaces the entry of each marketplace `put` names (in place; a new one
        is added at the end), removes the marketplaces `drop` names, writes the result as `write`
        does and returns it -- all while holding an exclusive lock on a sidecar file beside
        `path`, so two updates never lose each other's entries. Raises as `read` and `write` do,
        `LockError` when another holder keeps the sidecar lock past the bounded wait, and
        `OSError` when the sidecar cannot be made (it is never opened through a symlink)."""
        ...

    def read(self, path: Path) -> tuple[LockEntry, ...]:
        """Every entry in `path`, or none when there is no lock yet. Raises `LockError` for a
        lock that is truncated, corrupted or hand-edited, oversized, a symlink, not a regular
        file or malformed, or in a folder that cannot be searched (never read as "no lock"), and
        never returns part of one."""
        ...
