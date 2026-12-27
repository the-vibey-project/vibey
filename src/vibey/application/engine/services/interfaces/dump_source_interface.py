# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where a newer dump is announced; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.dump_release import DumpRelease


@runtime_checkable
class DumpSourceInterface(Protocol):
    @property
    def corpus(self) -> str:
        """The one corpus this source announces dumps of."""
        ...

    async def latest(self) -> DumpRelease: ...
