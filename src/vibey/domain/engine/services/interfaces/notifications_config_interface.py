# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.notification_webhook_config import NotificationWebhookConfig


@runtime_checkable
class NotificationsConfigInterface(Protocol):
    enabled: bool

    webhooks: tuple[NotificationWebhookConfig, ...]

    messaging: bool

    email_to: tuple[str, ...]

    sms_to: tuple[str, ...]

    remind_after_seconds: int

    remind_every_seconds: int

    max_reminders: int

    sweep_interval_seconds: int

    def reminders(self) -> Any:
        """The schedule a waiting gate is reminded on."""
        ...
