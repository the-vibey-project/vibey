# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ListSessions` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.claudeloop.services.interfaces.session_catalog_interface import (
        SessionCatalogInterface,
    )
    from vibey.domain.claudeloop.models.session_ref import SessionRef


@runtime_checkable
class ListSessionsInterface(Protocol):
    @staticmethod
    def list_sessions(
        catalog: SessionCatalogInterface, cwd: str | None = ...
    ) -> list[SessionRef]: ...
