# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `QueueReap` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.queue_reap_policy_interface import (
        QueueReapPolicyInterface,
    )


@runtime_checkable
class QueueReapInterface(Protocol):
    @classmethod
    def queue_reap_policy(cls) -> QueueReapPolicyInterface: ...
