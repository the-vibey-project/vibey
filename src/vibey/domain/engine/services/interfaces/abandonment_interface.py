# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Abandonment` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.abandonment_policy_interface import (
        AbandonmentPolicyInterface,
    )


@runtime_checkable
class AbandonmentInterface(Protocol):
    @classmethod
    def abandonment_policy(cls) -> AbandonmentPolicyInterface: ...
