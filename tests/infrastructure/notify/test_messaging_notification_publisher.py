# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Operator notifications on the messaging surface: replay-stable key and caller scope (#1013)."""

from __future__ import annotations

import re
from uuid import UUID, uuid4

import pytest

from vibey.domain.engine.services.surface_protocol import SurfaceProtocol
from vibey.infrastructure.engine.models.notification_event import NotificationEvent
from vibey.infrastructure.engine.models.notification_kind import NotificationKind
from vibey.infrastructure.engine.services.in_memory_messaging import InMemoryMessaging
from vibey.infrastructure.engine.services.interfaces.messaging_notification_publisher_interface import (
    MessagingNotificationPublisherInterface,
)
from vibey.infrastructure.engine.services.messaging_notification_publisher import (
    MessagingNotificationPublisher,
)
from vibey.infrastructure.engine.services.notification_service import NotificationService
from vibey.infrastructure.engine.services.surface_caller_scope import SurfaceCallerScope


class _ScopeRecordingMessaging(InMemoryMessaging):
    def __init__(self, scope: SurfaceCallerScope) -> None:
        super().__init__()
        self._scope = scope
        self.callers: list[UUID | None] = []
        self.keys: list[str | None] = []

    async def send_message(
        self, channel_id: str, message: str, *, idempotency_key: str | None = None
    ) -> None:
        self.callers.append(self._scope.current().project_id)
        self.keys.append(idempotency_key)
        await super().send_message(channel_id, message, idempotency_key=idempotency_key)


class _FailingMessaging(InMemoryMessaging):
    async def send_message(
        self, channel_id: str, message: str, *, idempotency_key: str | None = None
    ) -> None:
        raise RuntimeError("Matrix API error 502")


def _event(project_id: UUID, *, message: str = "answer the gate") -> NotificationEvent:
    return NotificationEvent(
        kind=NotificationKind.HUMAN_GATE_RAISED,
        project_id=project_id,
        title="Human Gate Raised",
        message=message,
        payload={"gate_id": "g-1", "notice": 0},
    )


async def test_an_event_is_one_message_with_a_stable_key() -> None:
    messaging = _ScopeRecordingMessaging(SurfaceCallerScope(process="test:0"))
    publisher = MessagingNotificationPublisher(messaging, room_id="!room:test")
    project_id = uuid4()

    assert await publisher.publish(_event(project_id)) is True

    assert messaging.sent == [
        {"channel_id": "!room:test", "message": "[vibey] Human Gate Raised\nanswer the gate"}
    ]
    key = messaging.keys[0]
    assert key is not None
    assert key.startswith(f"notify.{project_id}.human-gate-raised.")
    assert re.fullmatch(SurfaceProtocol.ID_PATTERN, key)


async def test_a_replayed_event_is_delivered_once() -> None:
    messaging = InMemoryMessaging()
    publisher = MessagingNotificationPublisher(messaging, room_id="!room:test")
    project_id = uuid4()

    await publisher.publish(_event(project_id))
    await publisher.publish(_event(project_id))  # a new timestamp, the same event
    assert len(messaging.sent) == 1

    await publisher.publish(_event(project_id, message="something else"))
    await publisher.publish(_event(uuid4()))
    assert len(messaging.sent) == 3


async def test_the_send_is_bound_to_the_events_project() -> None:
    scope = SurfaceCallerScope(process="test:0")
    messaging = _ScopeRecordingMessaging(scope)
    publisher = MessagingNotificationPublisher(messaging, room_id="!room:test", caller=scope)
    project_id = uuid4()

    await publisher.publish(_event(project_id))

    assert messaging.callers == [project_id]
    assert scope.current().project_id is None


async def test_a_failing_room_never_fails_the_work() -> None:
    publisher = MessagingNotificationPublisher(_FailingMessaging(), room_id="!room:test")
    assert await publisher.publish(_event(uuid4())) is False


def test_an_empty_room_is_refused() -> None:
    with pytest.raises(ValueError, match="room_id"):
        MessagingNotificationPublisher(InMemoryMessaging(), room_id="")


def test_the_publisher_satisfies_its_interface() -> None:
    publisher = MessagingNotificationPublisher(InMemoryMessaging(), room_id="!room:test")
    assert isinstance(publisher, MessagingNotificationPublisherInterface)


async def test_the_service_keeps_the_key_and_scope_for_an_opted_in_project() -> None:
    scope = SurfaceCallerScope(process="test:0")
    messaging = _ScopeRecordingMessaging(scope)
    service = NotificationService(messaging=messaging, messaging_room="!room:test", caller=scope)
    project_id = uuid4()
    for _ in range(2):
        result = await service.notify(
            project_id=project_id,
            kind="run_completed",
            title="Run Completed",
            message="done",
            config={"notifications": {"enabled": True}},
        )
        assert result == {"webhooks": [], "messaging": True}

    assert len(messaging.sent) == 1
    assert messaging.callers == [project_id, project_id]
