# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.notifications_config_interface import (
        NotificationsConfigInterface,
    )
from vibey.domain.engine.models.notice_reason import NoticeReason
from vibey.domain.engine.services.interfaces.notice_channels_interface import (
    NoticeChannelsInterface,
)


class NoticeChannels(NoticeChannelsInterface):
    """Reads a project's configured channels against what a sink reported. Stateless."""

    def silence(self, config: "NotificationsConfigInterface") -> NoticeReason | None:
        """Why no notice can reach anyone under `config`, or None when a channel exists."""
        if not config.enabled:
            return NoticeReason.DISABLED
        if not (config.webhooks or config.messaging or config.email_to or config.sms_to):
            return NoticeReason.NO_CHANNEL
        return None

    def undelivered(
        self, result: Mapping[str, object], config: "NotificationsConfigInterface"
    ) -> str | None:
        """Why an enabled project's notice was not delivered, or None when every
        configured channel reported delivery. A result is read, never trusted to be
        whole: a missing or short webhook list is a failure, not a success (12.e)."""
        if result.get("error"):
            return str(result["error"])
        if result.get("enabled") is False:
            return "notification service reported disabled"
        if config.messaging and result.get("messaging") is False:
            return "messaging delivery returned false"
        for channel, recipients in (("email", config.email_to), ("sms", config.sms_to)):
            if recipients and (reason := self._fan_out(result, channel, len(recipients))):
                return reason
        if not config.webhooks:
            return None
        return self._fan_out(result, "webhook", len(config.webhooks), key="webhooks")

    @staticmethod
    def _fan_out(
        result: Mapping[str, object], channel: str, expected: int, *, key: str | None = None
    ) -> str | None:
        """Why a channel that sends once per destination did not deliver to all of them,
        or None when it reported `expected` deliveries and every one succeeded."""
        deliveries = result.get(key or channel)
        if not isinstance(deliveries, Sequence) or isinstance(deliveries, str | bytes):
            return f"{channel} delivery results were missing"
        if len(deliveries) != expected:
            return f"{channel} delivery results did not match configured destinations"
        if any(delivery is not True for delivery in deliveries):
            return f"{channel} delivery returned false"
        return None
