# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_JsonThreadCatalog` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.thread_ref import ThreadRef


@runtime_checkable
class JsonThreadCatalogInterface(Protocol):
    def list_threads(self) -> Sequence[ThreadRef]: ...

    def get(self, thread_id: str) -> ThreadRef | None: ...

    def record(self, ref: ThreadRef) -> None: ...
