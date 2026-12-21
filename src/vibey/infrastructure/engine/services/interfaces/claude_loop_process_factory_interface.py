# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract behind `ClaudeLoopProcessFactory`.

Mirrors `vibey/infrastructure/engines/claudeloop_process_factory.py` (ADR-0016). Interfaces
declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.isolation_level import IsolationLevel


@runtime_checkable
class ClaudeLoopProcessFactoryInterface(Protocol):
    def build(
        self,
        project_config: Mapping[str, object],
        *,
        max_turns: int,
        max_dollars: float,
        spend_recorder: Any | None,
    ) -> tuple[Any, IsolationLevel]:
        """The bounded DESIGN/DECOMPOSE process for a project and the isolation it gives."""
        ...
