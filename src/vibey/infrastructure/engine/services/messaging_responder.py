# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The messaging surface's half of the shared interaction contract (#1510).

It keeps no count: the caller passes `interactions`. Every reply says it is a machine's
(Constitution III.4). Where the count is stored and the ledger record are still #1513's.
"""

from __future__ import annotations

import hashlib

from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)
from vibey.infrastructure.engine.models.inbound_message import InboundMessage
from vibey.infrastructure.engine.services.interfaces.messaging_responder_interface import (
    MessagingResponderInterface,
)
from vibey.infrastructure.gh.models.conversation_config import ConversationConfig
from vibey.infrastructure.gh.services.interfaces.interaction_policy_interface import (
    InteractionPolicyInterface,
)


class MessagingResponder(MessagingResponderInterface):
    def __init__(
        self,
        policy: InteractionPolicyInterface,
        messaging: MessagingPortInterface,
        *,
        reply_limit: int = 300,
        label: str = ConversationConfig().machine_label,
    ) -> None:
        self._policy = policy
        self._messaging = messaging
        self._reply_limit = reply_limit
        self._label = label

    async def respond(self, inbound: InboundMessage, *, interactions: int, reply: str) -> bool:
        if self._policy.is_own(inbound.author):
            return False
        if not self._policy.may_respond(inbound.author):
            return False
        if not self._policy.within_budget(interactions):
            return False
        text = self._policy.as_data(reply, limit=self._reply_limit)
        # One reply per message: a poll that reads it again is delivered once.
        key = None
        if inbound.message_id:
            key = f"reply.{hashlib.sha256(inbound.message_id.encode()).hexdigest()[:32]}"
        await self._messaging.send_message(
            inbound.channel_id, f"{self._label}\n\n{text}", idempotency_key=key
        )
        return True
