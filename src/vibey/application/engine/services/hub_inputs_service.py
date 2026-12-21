# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The hub's run-input route (ADR-0108): the one way a person's agent, over MCP or ACP, gives a
project a pasted text, and reads back what it has.

`vibey inputs` writes to the person's own state folder from a terminal. A chat client has no
terminal, so it asks the hub, which holds the same store (ADR-0104, ADR-0105) under the same
`[inputs]` limits, read from the person's own `vibey.toml` and never from a project's. An add is
authorised as `HubAction.RUN_WORK` (`run`) and a list as `HubAction.READ` (`view`) before
anything is read; the text is encoded as UTF-8 and handed to the run-input service, which
applies every rule and writes the ledger record of the digest, kind and size, never the content.
What comes back never carries the content either.

Declared by `interfaces/hub_inputs_service_interface.py::HubInputsServiceInterface`.
"""

from __future__ import annotations

from typing import cast
from uuid import UUID

from vibey.application.engine.contracts.hub_principal import HubPrincipal
from vibey.application.engine.services.interfaces.hub_inputs_service_interface import (
    HubInputsServiceInterface,
)
from vibey.application.engine.services.interfaces.run_inputs_service_interface import (
    RunInputsServiceInterface,
)
from vibey.domain.engine.models.hub_action import HubAction
from vibey.domain.engine.models.hub_forbidden import HubForbidden
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.domain.engine.services.interfaces.hub_scope_policy_interface import (
    HubScopePolicyInterface,
)
from vibey.domain.engine.services.run_input import RunInput


class HubInputsService(HubInputsServiceInterface):
    """Declared by `interfaces/hub_inputs_service_interface.py::HubInputsServiceInterface`."""

    def __init__(
        self,
        inputs: RunInputsServiceInterface,
        policy: HubScopePolicyInterface = HubScopeSupport.hub_scopes(),
    ) -> None:
        self._inputs = inputs
        self._policy = policy

    async def add(
        self, principal: HubPrincipal, project_id: UUID, name: str, text: str
    ) -> dict[str, object]:
        self._authorise(principal, HubAction.RUN_WORK)
        stored = await self._inputs.add(project_id, "paste", name, text.encode("utf-8"))
        item = cast(RunInput, stored)
        return self._item(item)

    async def listed(self, principal: HubPrincipal, project_id: UUID) -> dict[str, object]:
        self._authorise(principal, HubAction.READ)
        listing = await self._inputs.listed(project_id)
        return {
            "project_id": str(project_id),
            "inputs": [self._item(item) for item in listing.items],
            "skipped": listing.skipped,
        }

    def _authorise(self, principal: HubPrincipal, action: HubAction) -> None:
        if not self._policy.permits(principal.scopes, action):
            raise HubForbidden(f"{principal.name} may not {action.value}")

    @staticmethod
    def _item(item: RunInput) -> dict[str, object]:
        return {"digest": item.digest, "kind": item.kind, "name": item.name, "size": item.size}
