# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WebhookPublisher` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.notification_event import NotificationEvent


@runtime_checkable
class WebhookPublisherInterface(Protocol):
    def compute_signature(self, payload_bytes: bytes, secret: str) -> str: ...

    async def publish(
        self,
        event: NotificationEvent,
        url: str,
        secret: str | None = ...,
        timeout_seconds: float = ...,
    ) -> bool: ...
