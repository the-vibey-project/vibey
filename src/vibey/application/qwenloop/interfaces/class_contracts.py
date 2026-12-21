# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contracts for qwenloop's application coordinator."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable

from vibey.domain.qwenloop.config import (
    DEFAULT_CONTEXT_RENEWAL_TOKENS,
    DEFAULT_EMPTY_REPLY_REASONING_EXCERPT_CHARS,
    DEFAULT_MAX_EMPTY_REPLY_RETRIES,
    DEFAULT_MAX_RECORDED_ARGUMENT_CHARS,
    DEFAULT_MAX_STALLED_TURNS,
    DEFAULT_MAX_TOOL_RESULT_CHARS,
)
from vibey.domain.qwenloop.context_economy import ContextEconomy
from vibey.domain.qwenloop.model import ModelProfile, RunState, ServerInfo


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
        max_empty_reply_retries: int = DEFAULT_MAX_EMPTY_REPLY_RETRIES,
        max_recorded_argument_chars: int = DEFAULT_MAX_RECORDED_ARGUMENT_CHARS,
        empty_reply_reasoning_excerpt_chars: int = DEFAULT_EMPTY_REPLY_REASONING_EXCERPT_CHARS,
        max_tool_result_chars: int = DEFAULT_MAX_TOOL_RESULT_CHARS,
        context_renewal_tokens: int = DEFAULT_CONTEXT_RENEWAL_TOKENS,
        max_stalled_turns: int = DEFAULT_MAX_STALLED_TURNS,
        economy: ContextEconomy = ContextEconomy(),  # noqa: B008
        capabilities: str = "",
        opening_events: Sequence[Mapping[str, object]] = (),
    ) -> RunState:
        """One run to a verdict. `capabilities` is the run's capability block, carried after the
        system prompt's verdict rule; `opening_events` are recorded first in the run's events,
        right after the run is created (SP-LOOPS Phase 5, Task 8)."""
        ...
