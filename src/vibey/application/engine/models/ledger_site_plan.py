# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.application.engine.models.ledger_shard import LedgerShard


@dataclass(frozen=True, slots=True)
class LedgerSitePlan:
    """Every document of the static JSON surface, by relative path."""

    shard: LedgerShard
    documents: Mapping[str, Mapping[str, object]]
