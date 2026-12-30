# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Options` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Literal, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.services.interfaces.applied_capabilities_interface import (
        AppliedCapabilitiesInterface,
    )


@runtime_checkable
class OptionsInterface(Protocol):
    @staticmethod
    def build_turn_options(
        *,
        cwd: str,
        session_id: str | None = ...,
        resume: str | None = ...,
        continue_conversation: bool = ...,
        max_turns: int | None = ...,
        max_budget_usd: float | None = ...,
        retry_watchdog: bool = ...,
        model: str | None = ...,
        effort: str | None = ...,
        max_buffer_size: int | None = ...,
        include_partial_messages: bool = ...,
        permission_mode: Any = ...,
        add_dirs: list[str] | None = ...,
        skills: list[str] | Literal["all"] | None = ...,
        plugins: list[str] | None = ...,
        mcp_servers: dict[str, Any] | None = ...,
        can_use_tool: Any | None = ...,
        system_prompt_append: str = ...,
        allowed_tools: list[str] | None = ...,
        env: Mapping[str, str] | None = ...,
        cli_path: str | None = ...,
        applied: AppliedCapabilitiesInterface | None = ...,
        strict_mcp: bool = ...,
        confine_writes: bool = ...,
    ) -> Any:
        """``applied`` is the run's capability snapshot, laid over everything else on every connect (``capability_overlay.py``). Without one nothing is narrowed: a standalone run keeps what the SDK and Claude Code load by default (R5)."""
        ...

    @staticmethod
    def build_probe_options(
        *,
        cwd: str,
        resume: str | None = ...,
        max_buffer_size: int | None = ...,
        model: str | None = ...,
        env: Mapping[str, str] | None = ...,
        cli_path: str | None = ...,
    ) -> Any:
        """Deliberately minimal: one throwaway turn purely to re-check capacity. No CLAUDE.md, no tools, no persisted transcript. See docs/architecture/decisions/0004-adaptive-waiting-with-probes-not-sleep.md."""
        ...
