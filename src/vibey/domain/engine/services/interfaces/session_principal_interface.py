# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract behind an engine session's own web-only hub principal.

Mirrors `vibey/domain/session_principal.py` (ADR-0016, SP-LOOPS Phase 6). Interfaces declare;
they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.hub_scope import HubScope


@runtime_checkable
class SessionPrincipalInterface(Protocol):
    """One engine session's hub principal: its name, its run, when it expires, and the one
    scope it holds."""

    name: str

    run_id: UUID

    expires_at: float

    @property
    def scopes(self) -> frozenset[HubScope]:
        """Always exactly `{HubScope.WEB}`."""
        ...
