# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.forge_read import ForgeRead


@runtime_checkable
class ForgeReaderInterface(Protocol):
    """Reads one forge's artifact classes for one repository. Never writes to the forge."""

    forge: str
    repository: str

    def read(self, forge_class: str, since: str | None) -> ForgeRead:
        """Walk one class, every page of it, and return what the forge said.

        `since` is an ISO 8601 UTC moment, or `None` for everything. A class that can be
        filtered by update time is filtered by it; one that cannot is walked whole, and the
        store's content digest keeps the records it had already seen from being written
        twice. Never raises for anything the forge does: a missing client, a failed call or
        an answer of the wrong shape all come back as `ForgeRead.problem`. An unknown class
        name is the caller's mistake and raises `ValueError`.
        """
        ...
