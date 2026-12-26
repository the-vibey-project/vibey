# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One operator notification on the messaging surface (#1013).

Matrix is the sovereign default behind the port (sub-doctrine 8.b), so nothing here names it.
"""

from __future__ import annotations

import hashlib

from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.notification_event import NotificationEvent
from vibey.infrastructure.engine.services.interfaces.messaging_notification_publisher_interface import (
    MessagingNotificationPublisherInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_caller_scope_interface import (
    SurfaceCallerScopeInterface,
)


class MessagingNotificationPublisher(MessagingNotificationPublisherInterface):
    def __init__(
        self,
        messaging: MessagingPortInterface,
        *,
        room_id: str,
        caller: SurfaceCallerScopeInterface | None = None,
    ) -> None:
        if not room_id:
            raise ValueError("room_id must not be empty")
        self._messaging = messaging
        self._room_id = room_id
        self._caller = caller

    @staticmethod
    def _key(event: NotificationEvent) -> str:
        """The same for a replay of the event, so the surface delivers it once.

        The timestamp is left out: it is when this attempt was made, not what it says.
        """
        content = event.to_dict()
        del content["timestamp"]
        digest = hashlib.sha256(Ledger.canonical_bytes(content)).hexdigest()[:32]
        return f"notify.{event.project_id}.{event.kind.value.replace('_', '-')}.{digest}"

    async def publish(self, event: NotificationEvent) -> bool:
        text = f"[vibey] {event.title}\n{event.message}"
        key = self._key(event)
        try:
            if self._caller is None:
                await self._messaging.send_message(self._room_id, text, idempotency_key=key)
            else:
                with self._caller.bind(project_id=event.project_id):
                    await self._messaging.send_message(self._room_id, text, idempotency_key=key)
        except Exception:  # noqa: BLE001 - a notification is never a failure path
            return False
        return True
