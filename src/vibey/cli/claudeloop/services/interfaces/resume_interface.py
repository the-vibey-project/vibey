# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Resume` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ResumeInterface(Protocol):
    @staticmethod
    def resume(
        ctx: Any,
        session_id: str | None = ...,
        cwd_dir: Path | None = ...,
        max_turns: int | None = ...,
        max_dollars: float | None = ...,
        max_wait_seconds: float | None = ...,
        profile: str | None = ...,
        model: str | None = ...,
        effort: str | None = ...,
        preset: str | None = ...,
        continue_prompt: str | None = ...,
        done_marker: str | None = ...,
        log_level: str = ...,
        log_file: Path | None = ...,
        log_chatter: str | None = ...,
        auto_model: bool = ...,
        stream_ui: bool = ...,
        wind_down_at_spec: str | None = ...,
    ) -> None:
        """Resume a Claude Code session and run it autonomously to completion. With --session-id, resumes that specific session. Without it, auto-selects the most recently modified session for the current directory and prints a warning banner naming exactly which one before doing anything."""
        ...
