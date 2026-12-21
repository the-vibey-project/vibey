# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.ledger_shard_store_interface import (
    LedgerShardStoreInterface,
)


@runtime_checkable
class JsonlShardStoreInterface(LedgerShardStoreInterface, Protocol):
    def path(self, forge_class: str) -> Path: ...
