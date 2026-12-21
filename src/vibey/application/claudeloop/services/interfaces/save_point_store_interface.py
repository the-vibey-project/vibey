# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Durable run state seams specific to claudeloop's own design.

``RunStateStore`` and ``SessionLock`` moved to
``vibey.application.runners.interfaces.storage`` (they converge
verbatim across the runner family, modulo the domain-typed save-point and
snapshot result types below, which stay generic in the shared version).
``SavePointStore`` and ``RunSnapshotSink`` stay here, typed against this
runner's own domain save-point/snapshot vocabulary, because one of the
four runners in this family has a materially thinner save-point API (no
``changes_since``, plain string refs) and a differently shaped snapshot
sink -- a genuine design difference, not a naming one, so those two
protocols were not pulled into the shared package.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.models.save_point_ref import SavePointRef
    from vibey.domain.claudeloop.models.unwind_result import UnwindResult


@runtime_checkable
class SavePointStoreInterface(Protocol):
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
    ) -> SavePointRef | None: ...

    def list_points(self, run_id: str) -> list[SavePointRef]: ...

    def unwind(self, *, run_id: str, to: str, backup: bool) -> UnwindResult: ...

    def changes_since(self, since_sha: str | None) -> str: ...
