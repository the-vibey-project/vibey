# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RenderSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.codexloop.contracts.run_result import RunResult
    from vibey.domain.codexloop.models.thread_ref import ThreadRef


@runtime_checkable
class RenderSupportInterface(Protocol):
    @staticmethod
    def render_result(result: RunResult) -> str: ...

    @staticmethod
    def render_threads(threads: Sequence[ThreadRef]) -> str: ...

    @staticmethod
    def render_runs(records: Sequence[Mapping[str, object]]) -> str: ...

    @staticmethod
    def render_status(record: Mapping[str, object] | None) -> str: ...

    @staticmethod
    def render_logs(text: str) -> str: ...
