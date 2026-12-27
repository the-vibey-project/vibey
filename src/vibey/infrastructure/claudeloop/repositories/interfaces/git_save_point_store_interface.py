# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GitSavePointStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.models.save_point_ref import SavePointRef
    from vibey.domain.claudeloop.models.unwind_result import UnwindResult


@runtime_checkable
class GitSavePointStoreInterface(Protocol):
    def create(
        self,
        *,
        run_id: str,
        label: str,
        message: str | None = ...,
        attempt: int | None = ...,
        verdict_name: str = ...,
        summary: str = ...,
        remaining_work: tuple[str, ...] = ...,
    ) -> SavePointRef | None: ...

    def list_points(self, run_id: str) -> list[SavePointRef]: ...

    def unwind(self, *, run_id: str, to: str, backup: bool) -> UnwindResult: ...

    def changes_since(self, since_sha: str | None) -> str: ...
