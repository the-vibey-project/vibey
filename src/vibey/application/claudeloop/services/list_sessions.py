# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.claudeloop.services.interfaces.list_sessions_interface import (
    ListSessionsInterface,
)
from vibey.application.claudeloop.services.interfaces.session_catalog_interface import (
    SessionCatalogInterface,
)
from vibey.domain.claudeloop.models.session_ref import SessionRef


class ListSessions(ListSessionsInterface):
    """Use case: list known Claude Code sessions for the current (or a given)
    working directory."""

    @staticmethod
    def list_sessions(catalog: SessionCatalogInterface, cwd: str | None = None) -> list[SessionRef]:
        return catalog.list_all(cwd)
