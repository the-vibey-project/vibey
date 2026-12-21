# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.claudeloop.contracts.run_result import RunResult
from vibey.application.claudeloop.services.autonomous_runner import AutonomousRunner
from vibey.application.claudeloop.services.interfaces.resume_session_interface import (
    ResumeSessionInterface,
)
from vibey.application.claudeloop.services.interfaces.session_catalog_interface import (
    SessionCatalogInterface,
)
from vibey.application.claudeloop.services.run_plan import RunPlan
from vibey.domain.claudeloop.models.invalid_session_selector_error import (
    InvalidSessionSelectorError,
)
from vibey.domain.claudeloop.models.session_ref import SessionRef


class ResumeSession(ResumeSessionInterface):
    """Use cases: resume a specific session, or auto-select the most recently
    modified one for a working directory."""

    @staticmethod
    async def resume_explicit(
        runner: AutonomousRunner,
        *,
        continue_prompt: str = "Continue exactly where you left off.",
    ) -> RunResult:
        """Resume via a session_id the AgentGateway was already constructed with
        (see infrastructure/agent/gateway.py — resume/continuation is an option
        passed at ClaudeAgentOptions construction time, not per-call)."""
        prompt = RunPlan.with_done_marker_instruction(continue_prompt)
        return await runner.run(initial_prompt=prompt, continue_prompt=prompt)

    @staticmethod
    def resolve_most_recent(catalog: SessionCatalogInterface, cwd: str) -> SessionRef:
        ref = catalog.most_recent(cwd)
        if ref is None:
            raise InvalidSessionSelectorError(
                f"No prior Claude Code sessions found for this directory ({cwd}). "
                "Pass a plan file to start fresh, or --session-id to target a specific "
                "session."
            )
        return ref
