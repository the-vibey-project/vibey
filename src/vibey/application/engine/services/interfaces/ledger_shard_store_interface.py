# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.ledger_shard import LedgerShard


@runtime_checkable
class LedgerShardStoreInterface(Protocol):
    """Keeps a published shard: the file a repository commits (sub-doctrine 7.a's
    "the shard the repository holds"). Read back by a site build that has no
    database, so reading checks everything it can about the file's shape."""

    def write(self, shard: LedgerShard, path: Path) -> None:
        """Write the shard to `path`, replacing whatever was there."""
        ...

    def read(self, path: Path) -> LedgerShard:
        """The shard at `path`. Raises `InvalidLedgerShard` for a file that is not one."""
        ...
