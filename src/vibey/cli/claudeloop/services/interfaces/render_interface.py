# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Render` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.models.session_ref import SessionRef


@runtime_checkable
class RenderInterface(Protocol):
    @staticmethod
    def render_doctor_checks(checks: Any) -> str: ...

    @staticmethod
    def render_session_list(sessions: list[SessionRef]) -> str: ...

    @staticmethod
    def render_session_warning(ref: SessionRef, cwd: str) -> str: ...
