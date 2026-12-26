# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The messaging surface's half of the shared interaction contract (#1510).

It keeps no count: the caller passes `interactions`. Where the count is stored, the reply label
and the ledger record are #1513's.
"""

from __future__ import annotations

from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)
from vibey.infrastructure.engine.models.inbound_message import InboundMessage
from vibey.infrastructure.engine.services.interfaces.messaging_responder_interface import (
    MessagingResponderInterface,
)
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
    ) -> None:
        self._policy = policy
        self._messaging = messaging
        self._reply_limit = reply_limit

    async def respond(self, inbound: InboundMessage, *, interactions: int, reply: str) -> bool:
        if self._policy.is_own(inbound.author):
            return False
        if not self._policy.may_respond(inbound.author):
            return False
        if not self._policy.within_budget(interactions):
            return False
        await self._messaging.send_message(
            inbound.channel_id, self._policy.as_data(reply, limit=self._reply_limit)
        )
        return True
