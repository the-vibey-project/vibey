# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The hub's web tools and the three seams they stand on (ADR-0102, SP-ACP Task 9b).

Mirrors `vibey/application/hub/web_tools_service.py` (ADR-0016). Interfaces declare; they never
consume. The search, fetch and audit seams are implemented in infrastructure: the hub process's
own local-first search (it holds the Brave key), the guarded fetch, and the ledger.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.hub_principal import HubPrincipal


@runtime_checkable
class WebToolsServiceInterface(Protocol):
    """Search and fetch for a principal holding `web`: bounded, budgeted and recorded."""

    async def search(
        self,
        principal: HubPrincipal,
        query: str,
        *,
        limit: int | None = ...,
        project_id: UUID | None = ...,
    ) -> dict[str, object]:
        """The results, framed as untrusted, and the backend that answered. Raises
        `HubForbidden`, `WebToolRefused`, `WebBudgetExhausted`, `WebToolUnavailable` or
        `WebToolFailed`; none of them, and no record, carries the query."""
        ...

    async def fetch(
        self, principal: HubPrincipal, url: str, *, project_id: UUID | None = ...
    ) -> dict[str, object]:
        """One public page as text inside a marked untrusted block. Raises as `search` does;
        the record names the hosts reached, never the URL."""
        ...
