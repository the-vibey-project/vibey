# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.models.session_ref import SessionRef


@runtime_checkable
class SessionCatalogInterface(Protocol):
    def most_recent(self, cwd: str) -> SessionRef | None: ...

    def list_all(self, cwd: str | None = ...) -> list[SessionRef]: ...
