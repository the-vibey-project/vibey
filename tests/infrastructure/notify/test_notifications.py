# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import hashlib
import hmac
import json
from uuid import uuid4

import pytest

from vibey.infrastructure.engine.models.notification_event import NotificationEvent
from vibey.infrastructure.engine.models.notification_kind import NotificationKind
from vibey.infrastructure.engine.services.notification_service import NotificationService
from vibey.infrastructure.engine.services.webhook_publisher import WebhookPublisher


def test_notification_event_creation_and_payload() -> None:
    project_id = uuid4()
    event = NotificationEvent(
        kind=NotificationKind.HUMAN_GATE_RAISED,
        project_id=project_id,
        title="Human Gate Raised",
        message="Awaiting approval for Phase 2",
        payload={"gate_id": "gate-123", "rule": "R1"},
    )

    data = event.to_dict()
    assert data["kind"] == "human_gate_raised"
    assert data["project_id"] == str(project_id)
    assert data["title"] == "Human Gate Raised"
    assert data["payload"]["gate_id"] == "gate-123"


def test_webhook_publisher_signature() -> None:
    publisher = WebhookPublisher()
    project_id = uuid4()
    event = NotificationEvent(
        kind=NotificationKind.BUDGET_EXCEEDED,
        project_id=project_id,
        title="Budget Exceeded",
        message="Spend exceeded $40.00",
        payload={"spend": 42.50, "cap": 40.0},
    )

    secret = "vibey-secret-key"
    payload_bytes = json.dumps(event.to_dict(), sort_keys=True).encode("utf-8")
    expected_sig = (
        "sha256=" + hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    )

    signature = publisher.compute_signature(payload_bytes, secret)
    assert signature == expected_sig


@pytest.mark.asyncio
async def test_notification_service_composite_dispatch() -> None:
    dispatched_webhooks: list[tuple[str, str, dict[str, object]]] = []

    class FakeWebhookPublisher:
        async def publish(self, ev: NotificationEvent, url: str, secret: str | None = None) -> bool:
            dispatched_webhooks.append((url, secret or "", ev.to_dict()))
            return True

    service = NotificationService(
        webhook_publisher=FakeWebhookPublisher(),  # type: ignore[arg-type]
        webhook_configs=[{"url": "https://example.com/webhook", "secret": "sec123"}],
    )

    project_id = uuid4()
    event = NotificationEvent(
        kind=NotificationKind.RUN_COMPLETED,
        project_id=project_id,
        title="Run Completed",
        message="Cycle 1 completed successfully",
        payload={"cycle": 1, "verdict": "pass"},
    )

    results = await service.dispatch(event)
    assert results == {"webhooks": [True]}
    assert "desktop" not in results
    assert len(dispatched_webhooks) == 1
    assert dispatched_webhooks[0][0] == "https://example.com/webhook"
    assert dispatched_webhooks[0][1] == "sec123"


@pytest.mark.asyncio
async def test_notification_service_with_no_channel_reports_only_empty_webhooks() -> None:
    service = NotificationService(
        webhook_publisher=WebhookPublisher(http_post_fn=lambda u, b, h: True),
        webhook_configs=[],
    )

    event = NotificationEvent(
        kind=NotificationKind.RUN_COMPLETED,
        project_id=uuid4(),
        title="Done",
        message="done",
    )

    assert not service.has_channels()
    assert await service.dispatch(event) == {"webhooks": []}


@pytest.mark.asyncio
async def test_a_retired_desktop_key_in_a_stored_project_config_is_ignored() -> None:
    """Stored project config JSON written before the desktop channel was retired still
    carries `"desktop"`: it must neither enable a channel nor break delivery."""
    service = NotificationService(
        webhook_publisher=WebhookPublisher(http_post_fn=lambda u, b, h: True),
    )

    result = await service.notify(
        project_id=uuid4(),
        kind=NotificationKind.RUN_COMPLETED.value,
        title="Done",
        message="done",
        config={"notifications": {"enabled": True, "desktop": True}},
    )

    assert result == {"enabled": False, "webhooks": []}


@pytest.mark.asyncio
async def test_notification_service_skips_empty_url_webhook() -> None:
    dispatched_webhooks: list[str] = []

    class FakeWebhookPublisher:
        async def publish(self, ev: NotificationEvent, url: str, secret: str | None = None) -> bool:
            dispatched_webhooks.append(url)
            return True

    service = NotificationService(
        webhook_publisher=FakeWebhookPublisher(),  # type: ignore[arg-type]
        webhook_configs=[{"url": "", "secret": "s"}, {"secret": "s2"}],
    )

    event = NotificationEvent(
        kind=NotificationKind.RUN_COMPLETED,
        project_id=uuid4(),
        title="Done",
        message="done",
    )

    results = await service.dispatch(event)
    assert results["webhooks"] == []
    assert len(dispatched_webhooks) == 0


@pytest.mark.asyncio
async def test_notification_service_uses_project_config_for_webhooks() -> None:
    delivered: list[tuple[str, NotificationEvent]] = []

    class FakeWebhookPublisher:
        async def publish(
            self, event: NotificationEvent, url: str, secret: str | None = None
        ) -> bool:
            delivered.append((f"{url}:{secret}", event))
            return True

    service = NotificationService(
        webhook_publisher=FakeWebhookPublisher(),  # type: ignore[arg-type]
    )
    project_id = uuid4()

    result = await service.notify(
        project_id=project_id,
        kind="human_gate_raised",
        title="Human Gate Raised",
        message="answer the gate",
        payload={"gate_id": "g-1"},
        config={
            "notifications": {
                "enabled": True,
                "webhooks": [{"url": " https://example.test/hook ", "secret": "s"}],
            }
        },
    )

    assert result == {"webhooks": [True]}
    assert [(key, event.kind) for key, event in delivered] == [
        ("https://example.test/hook:s", NotificationKind.HUMAN_GATE_RAISED)
    ]
    assert delivered[0][1].project_id == project_id


@pytest.mark.asyncio
async def test_notification_service_is_opt_in_and_contains_delivery_failures() -> None:
    service = NotificationService()

    disabled = await service.notify(
        project_id=uuid4(),
        kind="run_completed",
        title="Done",
        message="done",
        config={},
    )
    invalid_kind = await service.notify(
        project_id=uuid4(),
        kind="not-a-kind",
        title="Bad",
        message="bad",
        config={
            "notifications": {"enabled": True, "webhooks": [{"url": "https://example.test/hook"}]}
        },
    )

    assert disabled == {"enabled": False, "webhooks": []}
    assert invalid_kind["enabled"] is True
    assert invalid_kind["error"] == "ValueError"


@pytest.mark.asyncio
async def test_notification_service_ignores_non_sequence_webhook_config() -> None:
    service = NotificationService()

    result = await service.notify(
        project_id=uuid4(),
        kind="run_completed",
        title="Done",
        message="done",
        config={
            "notifications": {
                "enabled": True,
                "webhooks": {"url": "https://example.test/hook"},
            }
        },
    )

    assert result == {"enabled": False, "webhooks": []}


@pytest.mark.asyncio
async def test_notification_service_ignores_malformed_webhook_entries() -> None:
    service = NotificationService()

    result = await service.notify(
        project_id=uuid4(),
        kind="run_completed",
        title="Done",
        message="done",
        config={
            "notifications": {
                "enabled": True,
                "webhooks": [None, {"url": ""}, {"url": 17}],
            }
        },
    )

    assert result == {"enabled": False, "webhooks": []}
