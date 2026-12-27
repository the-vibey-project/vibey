# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Contracts for qwenloop's application coordinator."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.model_profile import ModelProfile
    from vibey.domain.qwenloop.models.run_state import RunState
    from vibey.domain.qwenloop.models.server_info import ServerInfo


@runtime_checkable
class AutonomousRunnerInterface(Protocol):
    async def run(
        self,
        *,
        run_id: str,
        plan: str,
        cwd: Path,
        profile: ModelProfile,
        server_info: ServerInfo,
        max_turns: int,
        max_empty_reply_retries: int = ...,
        max_recorded_argument_chars: int = ...,
        empty_reply_reasoning_excerpt_chars: int = ...,
        max_tool_result_chars: int = ...,
        context_renewal_tokens: int = ...,
        max_stalled_turns: int = ...,
        economy: Any = ...,
        capabilities: str = ...,
        opening_events: Sequence[Mapping[str, object]] = ...,
        model_selection: Mapping[str, str] | None = ...,
    ) -> RunState:
        """One run to a verdict. `capabilities` is the run's capability block, carried after the
        system prompt's verdict rule; `opening_events` are recorded first in the run's events,
        right after the run is created (SP-LOOPS Phase 5, Task 8)."""
        ...
