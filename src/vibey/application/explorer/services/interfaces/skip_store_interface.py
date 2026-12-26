# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where skips are kept. It only ever grows."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.explorer.models.skip_record import SkipRecord


@runtime_checkable
class SkipStoreInterface(Protocol):
    def append(self, record: SkipRecord) -> None:
        """Keep `record`. Nothing already kept is changed or removed."""
        ...

    def get(self, repository: str) -> SkipRecord | None:
        """The first record for `repository`, matched without regard to case."""
        ...
