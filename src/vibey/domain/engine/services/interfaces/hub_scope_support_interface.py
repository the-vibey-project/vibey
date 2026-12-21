# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HubScopeSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.hub_scope_policy_interface import (
        HubScopePolicyInterface,
    )


@runtime_checkable
class HubScopeSupportInterface(Protocol):
    @classmethod
    def required_scope(cls) -> Any: ...

    @classmethod
    def command_actions(cls) -> Any: ...

    @classmethod
    def hub_scopes(cls) -> HubScopePolicyInterface: ...
