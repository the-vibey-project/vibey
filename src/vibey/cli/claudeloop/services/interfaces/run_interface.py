# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Run` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class RunInterface(Protocol):
    @staticmethod
    def run(
        ctx: Any,
        plan_file: Path = ...,
        run_id: str | None = ...,
        cwd_dir: Path | None = ...,
        attach: list[Path] = ...,
        add_folder: list[Path] = ...,
        from_github: str | None = ...,
        skill: list[str] = ...,
        plugin: list[str] = ...,
        connector: list[str] = ...,
        append_system_prompt: list[str] = ...,
        import_issue: str | None = ...,
        web_search: bool = ...,
        deep_research: bool = ...,
        permission_mode: str = ...,
        slash: str | None = ...,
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
        max_buffer_size: int | None = ...,
        wind_down_at_spec: str | None = ...,
        allow_api_key: bool = ...,
        capabilities: Path | None = ...,
    ) -> None:
        """Seed a brand-new Claude Code session from PLAN_FILE and run it autonomously to completion — across turns, across rate-limit windows, across a credits top-up — never blocking on a human. See docs/guides/autonomous-runs.md."""
        ...
