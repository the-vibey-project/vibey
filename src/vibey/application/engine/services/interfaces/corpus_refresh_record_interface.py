# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The ledger's record of refreshes; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.dump_release import DumpRelease


@runtime_checkable
class CorpusRefreshRecordInterface(Protocol):
    async def latest(self, corpus: str) -> DumpRelease | None: ...

    async def record(self, release: DumpRelease, previous: DumpRelease | None) -> None: ...
