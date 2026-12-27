# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LazyInputStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.input_listing import InputListing
    from vibey.domain.engine.services.interfaces.run_input_interface import RunInputInterface


@runtime_checkable
class LazyInputStoreInterface(Protocol):
    def put(self, project_id: UUID, kind: Any, name: str, data: bytes) -> RunInputInterface: ...

    def restore(self, project_id: UUID, data: bytes) -> str: ...

    def get(self, project_id: UUID, digest: str, *, size: int) -> bytes: ...

    def listed(self, project_id: UUID) -> InputListing: ...

    def describe(self) -> str: ...
