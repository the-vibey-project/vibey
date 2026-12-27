# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.models.shard_header import ShardHeader
from vibey.domain.engine.models.ledger_event import LedgerEvent


@dataclass(frozen=True, slots=True)
class LedgerShard:
    """The shard a repository holds."""

    header: ShardHeader
    records: tuple[LedgerEvent, ...]
