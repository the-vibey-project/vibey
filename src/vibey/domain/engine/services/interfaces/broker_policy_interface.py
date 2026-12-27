# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.queue_attachment import QueueAttachment
    from vibey.domain.engine.services.interfaces.policy_document_interface import (
        PolicyDocumentInterface,
    )


@runtime_checkable
class BrokerPolicyInterface(Protocol):
    """The broker policy vibey reconciles onto the queues it owns."""

    name: str

    def owns(self, queue: str) -> bool: ...

    def is_dead_letter(self, queue: str) -> bool: ...

    def documents(self) -> tuple[PolicyDocumentInterface, ...]:
        """Quorum, classic, then the quorum dead-letter queues' own."""
        ...

    def expected_for(self, kind: str, queue: str = "") -> PolicyDocumentInterface | None: ...

    def attachment_gaps(self, queues: Iterable[QueueAttachment]) -> tuple[str, ...]:
        """Every owned queue the broker says does not carry vibey's policy, and why."""
        ...
