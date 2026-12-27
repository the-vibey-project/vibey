# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The installed corpus, wherever it is kept; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.dump_release import DumpRelease


@runtime_checkable
class CorpusInterface(Protocol):
    async def installed(self, corpus: str) -> DumpRelease | None:
        """The release the corpus holds now, or None when it holds nothing."""
        ...

    async def install(self, release: DumpRelease) -> None:
        """Bring the corpus to `release`. Safe to repeat after an interruption."""
        ...

    async def size_bytes(self, corpus: str) -> int:
        """The bytes the installed corpus takes."""
        ...
