# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Takes what a chat surface received to the responder (#1513).

The watermark moves only when a whole batch was handled, so a failed send is read again
(at least once), and a message already answered is skipped. Both it and the per-channel
interaction count live in this object: nothing here survives a restart.
"""

from __future__ import annotations

from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.infrastructure.engine.services.interfaces.messaging_inbound_port_interface import (
    MessagingInboundPortInterface,
)
from vibey.infrastructure.engine.services.interfaces.messaging_inbox_interface import (
    MessagingInboxInterface,
)
from vibey.infrastructure.engine.services.interfaces.messaging_reply_composer_interface import (
    MessagingReplyComposerInterface,
)
from vibey.infrastructure.engine.services.interfaces.messaging_responder_interface import (
    MessagingResponderInterface,
)


class MessagingInbox(MessagingInboxInterface):
    def __init__(
        self,
        inbound: MessagingInboundPortInterface,
        responder: MessagingResponderInterface,
        composer: MessagingReplyComposerInterface,
        *,
        logger: LoggerInterface,
        since: str | None = None,
    ) -> None:
        self._inbound = inbound
        self._responder = responder
        self._composer = composer
        self._log = logger
        self._watermark = since
        self._used: dict[str, int] = {}
        self._answered: set[str] = set()

    @property
    def watermark(self) -> str | None:
        return self._watermark

    async def poll(self) -> int:
        batch = await self._inbound.receive(self._watermark)
        for channel in batch.truncated:
            self._log.warning("messaging.inbound_truncated", channel=channel)
        sent = 0
        for message in batch.messages:
            if message.message_id and message.message_id in self._answered:
                continue
            reply = await self._composer.compose(message)
            if reply is None:
                continue
            used = self._used.get(message.channel_id, 0)
            if await self._responder.respond(message, interactions=used, reply=reply):
                self._used[message.channel_id] = used + 1
                self._answered.add(message.message_id)
                sent += 1
        self._watermark = batch.watermark
        return sent
