# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.notification_webhook_config import NotificationWebhookConfig
from vibey.domain.engine.services.gate_notice import GateNotice
from vibey.domain.engine.services.interfaces.notifications_config_interface import (
    NotificationsConfigInterface,
)
from vibey.domain.engine.services.reminder_schedule import ReminderSchedule


@dataclass(frozen=True, slots=True)
class NotificationsConfig(NotificationsConfigInterface):
    """Operator notifications for a project.

    Notifications stay opt-in because outbound webhooks, messages, email and SMS are
    side effects, and no channel reaches a person with zero configuration. Once
    enabled, messaging defaults on (it still needs a room on the host) and webhook,
    email and SMS destinations are explicit. There is no OS desktop channel: it was
    retired when ACP became the primary interface, so gates and phase changes
    surface in the chat and in `vibey gates`. A `desktop` key left in an older
    `vibey.toml` is read and ignored, never an error (ADR-0101).

    Whether a gate's notices reached anyone is recorded either way (`GateNotified`
    / `GateNoticeUndeliverable`), and `vibey doctor` counts the gates nobody will
    be told about. A gate still open `remind_after_seconds` after it was raised is
    reminded about every `remind_every_seconds`, at most `max_reminders` times (0:
    never); an idle worker looks for due reminders every `sweep_interval_seconds`.
    """

    enabled: bool = False
    webhooks: tuple[NotificationWebhookConfig, ...] = ()
    messaging: bool = True
    email_to: tuple[str, ...] = ()
    sms_to: tuple[str, ...] = ()
    remind_after_seconds: int = GateNotice.DEFAULT_REMIND_AFTER_SECONDS
    remind_every_seconds: int = GateNotice.DEFAULT_REMIND_EVERY_SECONDS
    max_reminders: int = GateNotice.DEFAULT_MAX_REMINDERS
    sweep_interval_seconds: int = GateNotice.DEFAULT_SWEEP_INTERVAL_SECONDS

    def __post_init__(self) -> None:
        for name in ("remind_after_seconds", "remind_every_seconds", "sweep_interval_seconds"):
            if getattr(self, name) < 1:
                raise ConfigError(f"notifications.{name}", "must be at least 1")
        if self.max_reminders < 0:
            raise ConfigError("notifications.max_reminders", "must not be negative")

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "NotificationsConfig":
        """Read `[notifications]` from a whole parsed document -- a vibey.toml, or the
        configuration a project was stored with. Needs nothing else in it."""
        from vibey.domain.engine.services.config import Config

        return Config._parse_notifications(dict(data))

    def reminders(self) -> ReminderSchedule:
        return ReminderSchedule(
            after_seconds=self.remind_after_seconds,
            every_seconds=self.remind_every_seconds,
            max_reminders=self.max_reminders,
        )
