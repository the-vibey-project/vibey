# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MessagingNotificationPublisher` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.notification_event import NotificationEvent


@runtime_checkable
class MessagingNotificationPublisherInterface(Protocol):
    async def publish(self, event: NotificationEvent) -> bool:
        """Send one event to the room. Never raises; False means it was not accepted."""
        ...
