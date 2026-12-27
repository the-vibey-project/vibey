# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The hub's run-input route: give a project a pasted text, and list what it has (ADR-0108).

Mirrors `vibey/application/hub/hub_inputs_service.py` (ADR-0016). Interfaces declare; they never
consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.hub_principal import HubPrincipal


@runtime_checkable
class HubInputsServiceInterface(Protocol):
    """A project's run inputs, over the hub, for the person's agent (ADR-0104, ADR-0105)."""

    async def add(
        self, principal: HubPrincipal, project_id: UUID, name: str, text: str
    ) -> dict[str, object]:
        """Stores `text` as the project's next run input (kind `paste`, named `name`) and
        returns its digest, kind, name and size, never its content. Needs `run`. Raises
        `HubForbidden`, `UnknownProject`, `RunInputRefused` (a name or size vibey refuses),
        `InputStoreUnavailable` (retry later) or `InputStoreError`; nothing is written on a
        refusal."""
        ...

    async def listed(self, principal: HubPrincipal, project_id: UUID) -> dict[str, object]:
        """The project's inputs in the order added, as digest, kind, name and size, and how
        many index lines were skipped as unreadable. Needs `view`. Raises `HubForbidden`,
        `UnknownProject` or `InputStoreError`."""
        ...
