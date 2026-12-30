# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.services.interfaces.backend_identity_interface import (
        BackendIdentityInterface,
    )


@runtime_checkable
class RunBackendHistoryInterface(Protocol):
    def last_backend(self, session_id: str) -> BackendIdentityInterface | None:
        """The backend a session's most recent recorded run used, if any recorded one."""
        ...

    def asked_strict_mcp(self, session_id: str) -> bool: ...

    def asked_confine_writes(self, session_id: str) -> bool: ...
