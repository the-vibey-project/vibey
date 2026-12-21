# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for forwarding a validated `HubCall` to the local hub (ADR-0100)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.hub_call import HubCall
    from vibey.domain.engine.models.hub_scope import HubScope
    from vibey.infrastructure.engine.contracts.hub_gateway_response import HubGatewayResponse


@runtime_checkable
class HubGatewayInterface(Protocol):
    def agent_scopes(self) -> frozenset[HubScope]:
        """The scopes declared for the agent principal on this hub."""
        ...

    def call(self, call: HubCall) -> HubGatewayResponse:
        """Execute ``call`` against the running hub, auto-starting it once if needed."""
        ...

    def reach(self, call: HubCall) -> HubGatewayResponse:
        """Execute ``call`` against the running hub, never starting it: a hub that is not
        running, or does not answer, is a `HubGatewayError` at once."""
        ...
