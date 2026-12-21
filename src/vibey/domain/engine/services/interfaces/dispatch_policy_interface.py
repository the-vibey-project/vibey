# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DispatchPolicy` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.dispatch_miss_policy_interface import (
        DispatchMissPolicyInterface,
    )


@runtime_checkable
class DispatchPolicyInterface(Protocol):
    @classmethod
    def dispatch_miss_policy(cls) -> DispatchMissPolicyInterface: ...
