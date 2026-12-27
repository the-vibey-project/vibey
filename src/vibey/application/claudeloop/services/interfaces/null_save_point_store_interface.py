# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_NullSavePointStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class NullSavePointStoreInterface(Protocol):
    def create(
        self,
        *,
        run_id: str,
        label: str,
        message: str = ...,
        attempt: int | None = ...,
        verdict_name: str = ...,
        summary: str = ...,
        remaining_work: tuple[str, ...] = ...,
    ) -> None: ...

    def list_points(self, run_id: str) -> list[Any]: ...

    def unwind(self, *, run_id: str, to: str, backup: bool) -> Any: ...

    def changes_since(self, since_sha: str | None) -> str: ...
