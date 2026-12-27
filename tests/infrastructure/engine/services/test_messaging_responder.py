# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The messaging surface answers only what the shared interaction contract allows (#1510)."""

from __future__ import annotations

from tests.fakes.interaction import InMemoryInteractionPolicy
from vibey.infrastructure.engine.models.inbound_message import InboundMessage
from vibey.infrastructure.engine.services.in_memory_messaging import InMemoryMessaging
from vibey.infrastructure.engine.services.interfaces.messaging_responder_interface import (
    MessagingResponderInterface,
)
from vibey.infrastructure.engine.services.messaging_responder import MessagingResponder

_LABEL = "> Machine reply from vibey (automated, not a person)."


def _inbound(author: str) -> InboundMessage:
    return InboundMessage(channel_id="!room:host", author=author, body="hello")


async def _respond(policy: InMemoryInteractionPolicy, author: str, *, used: int = 0) -> list[dict]:
    messaging = InMemoryMessaging()
    responder = MessagingResponder(policy, messaging)
    sent = await responder.respond(_inbound(author), interactions=used, reply="done")
    assert sent is bool(messaging.sent)
    return messaging.sent


async def test_the_automations_own_message_is_never_answered() -> None:
    policy = InMemoryInteractionPolicy(own=frozenset({"bot"}), trusted=frozenset({"bot"}))

    assert await _respond(policy, "bot") == []
    assert policy.asked == [("is_own", "bot")]


async def test_a_stranger_gets_no_answer_by_default() -> None:
    assert await _respond(InMemoryInteractionPolicy(), "stranger") == []


async def test_a_spent_budget_gets_no_answer() -> None:
    policy = InMemoryInteractionPolicy(trusted=frozenset({"me"}), budget=2)

    assert await _respond(policy, "me", used=2) == []


async def test_an_allowed_author_gets_one_reply_passed_through_as_data() -> None:
    policy = InMemoryInteractionPolicy(trusted=frozenset({"me"}))

    assert await _respond(policy, "me") == [
        {"channel_id": "!room:host", "message": f"{_LABEL}\n\ndata:done"}
    ]
    assert [question for question, _ in policy.asked] == [
        "is_own",
        "may_respond",
        "within_budget",
        "as_data",
    ]


async def test_the_reply_length_is_a_setting() -> None:
    messaging = InMemoryMessaging()
    responder = MessagingResponder(
        InMemoryInteractionPolicy(trusted=frozenset({"me"})), messaging, reply_limit=6
    )

    assert await responder.respond(_inbound("me"), interactions=0, reply="done")
    assert messaging.sent[0]["message"] == f"{_LABEL}\n\ndata:d"


def test_the_responder_satisfies_its_interface() -> None:
    responder = MessagingResponder(InMemoryInteractionPolicy(), InMemoryMessaging())

    assert isinstance(responder, MessagingResponderInterface)
