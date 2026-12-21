# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ResumeSession` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.claudeloop.contracts.run_result import RunResult
    from vibey.application.claudeloop.services.interfaces.autonomous_runner_interface import (
        AutonomousRunnerInterface,
    )
    from vibey.application.claudeloop.services.interfaces.session_catalog_interface import (
        SessionCatalogInterface,
    )
    from vibey.domain.claudeloop.models.session_ref import SessionRef


@runtime_checkable
class ResumeSessionInterface(Protocol):
    @staticmethod
    async def resume_explicit(
        runner: AutonomousRunnerInterface, *, continue_prompt: str = ...
    ) -> RunResult:
        """Resume via a session_id the AgentGateway was already constructed with (see infrastructure/agent/gateway.py — resume/continuation is an option passed at ClaudeAgentOptions construction time, not per-call)."""
        ...

    @staticmethod
    def resolve_most_recent(catalog: SessionCatalogInterface, cwd: str) -> SessionRef: ...
