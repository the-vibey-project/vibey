# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A message a chat surface received reaches the responder, once, labelled (#1513)."""

from __future__ import annotations

import io
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from email.message import Message

import pytest

from tests.fakes.interaction import InMemoryInteractionPolicy
from tests.fakes.observability import RecordingLogger
from vibey.domain.engine.services.surface_protocol import SurfaceProtocol
from vibey.infrastructure.engine.models.inbound_message import InboundMessage
from vibey.infrastructure.engine.services.in_memory_messaging import InMemoryMessaging
from vibey.infrastructure.engine.services.in_memory_messaging_inbound import (
    InMemoryMessagingInbound,
)
from vibey.infrastructure.engine.services.interfaces.in_memory_messaging_inbound_interface import (
    InMemoryMessagingInboundInterface,
)
from vibey.infrastructure.engine.services.interfaces.matrix_messaging_inbound_adapter_interface import (
    MatrixMessagingInboundAdapterInterface,
)
from vibey.infrastructure.engine.services.interfaces.messaging_inbox_interface import (
    MessagingInboxInterface,
)
from vibey.infrastructure.engine.services.interfaces.messaging_reply_composer_interface import (
    MessagingReplyComposerInterface,
)
from vibey.infrastructure.engine.services.matrix_messaging_inbound_adapter import (
    MatrixMessagingInboundAdapter,
)
from vibey.infrastructure.engine.services.messaging_inbox import MessagingInbox
from vibey.infrastructure.engine.services.messaging_responder import MessagingResponder


class _Composer(MessagingReplyComposerInterface):
    async def compose(self, inbound: InboundMessage) -> str | None:
        return None if inbound.body == "quiet" else f"heard {inbound.body}"


class _KeyRecordingMessaging(InMemoryMessaging):
    def __init__(self) -> None:
        super().__init__()
        self.keys: list[str | None] = []
        self.failing = False

    async def send_message(
        self, channel_id: str, message: str, *, idempotency_key: str | None = None
    ) -> None:
        if self.failing:
            raise RuntimeError("Matrix API error 502")
        self.keys.append(idempotency_key)
        await super().send_message(channel_id, message, idempotency_key=idempotency_key)


def _message(message_id: str, body: str = "hello", author: str = "me") -> InboundMessage:
    return InboundMessage("!room:host", author, body, message_id)


class _Desk:
    def __init__(self, budget: int = 10) -> None:
        self.inbound = InMemoryMessagingInbound()
        self.outbound = _KeyRecordingMessaging()
        self.logger = RecordingLogger()
        policy = InMemoryInteractionPolicy(trusted=frozenset({"me"}), budget=budget)
        self.inbox = MessagingInbox(
            self.inbound,
            MessagingResponder(policy, self.outbound),
            _Composer(),
            logger=self.logger,
        )


async def test_history_is_not_answered_and_what_follows_is_answered_once() -> None:
    desk = _Desk()
    desk.inbound.enqueue(_message("$old"))
    assert await desk.inbox.poll() == 0

    desk.inbound.enqueue(_message("$new"))
    assert await desk.inbox.poll() == 1
    assert await desk.inbox.poll() == 0

    (sent,) = desk.outbound.sent
    assert sent["message"].startswith("> Machine reply from vibey")
    assert sent["message"].endswith("data:heard hello")
    key = desk.outbound.keys[0]
    assert key is not None and re.fullmatch(SurfaceProtocol.ID_PATTERN, key)


async def test_the_channel_budget_stops_the_replies() -> None:
    desk = _Desk(budget=1)
    await desk.inbox.poll()
    desk.inbound.enqueue(_message("$1"))
    desk.inbound.enqueue(_message("$2"))

    assert await desk.inbox.poll() == 1
    assert len(desk.outbound.sent) == 1


async def test_nothing_is_said_without_words_or_to_a_stranger() -> None:
    desk = _Desk()
    await desk.inbox.poll()
    desk.inbound.enqueue(_message("$1", "quiet"))
    desk.inbound.enqueue(_message("$2", author="stranger"))

    assert await desk.inbox.poll() == 0
    assert desk.outbound.sent == []


async def test_a_failed_send_leaves_the_watermark_and_the_retry_does_not_repeat() -> None:
    desk = _Desk()
    await desk.inbox.poll()
    before = desk.inbox.watermark
    desk.inbound.enqueue(_message("$1"))
    assert await desk.inbox.poll() == 1
    after = desk.inbox.watermark
    assert after != before

    desk.inbound.enqueue(_message("$2"))
    desk.outbound.failing = True
    with pytest.raises(RuntimeError):
        await desk.inbox.poll()
    assert desk.inbox.watermark == after

    desk.outbound.failing = False
    assert await desk.inbox.poll() == 1
    assert len(desk.outbound.sent) == 2


async def test_a_message_read_twice_is_answered_once_and_one_without_an_id_has_no_key() -> None:
    desk = _Desk()
    await desk.inbox.poll()
    desk.inbound.enqueue(_message("$1"))
    desk.inbound.enqueue(_message("$1"))
    desk.inbound.enqueue(_message(""))

    assert await desk.inbox.poll() == 2
    assert desk.outbound.keys[-1] is None


class _Homeserver:
    def __init__(self, body: object, status: int = 200) -> None:
        self.body = body
        self.status = status
        self.requests: list[urllib.request.Request] = []

    def __call__(
        self, request: urllib.request.Request, /, *, timeout: float | None = None
    ) -> io.BytesIO:
        self.requests.append(request)
        if self.status >= 400:
            raise urllib.error.HTTPError(
                request.full_url, self.status, "Forbidden", Message(), None
            )
        return io.BytesIO(json.dumps(self.body).encode())


def _text(
    event_id: str, msgtype: str = "m.text", kind: str = "m.room.message"
) -> dict[str, object]:
    return {
        "type": kind,
        "sender": "@ann:host",
        "event_id": event_id,
        "content": {"msgtype": msgtype, "body": "hello"},
    }


SYNC = {
    "next_batch": "s2",
    "rooms": {
        "join": {
            "!room:host": {
                "timeline": {
                    "limited": True,
                    "events": [_text("$1"), _text("$2", "m.notice"), _text("$3", kind="m.sticker")],
                }
            },
            "!quiet:host": {},
        }
    },
}


async def test_matrix_sync_yields_text_messages_after_the_watermark() -> None:
    server = _Homeserver(SYNC)
    adapter = MatrixMessagingInboundAdapter(url="https://m.test/", token="t", opener=server)

    batch = await adapter.receive("s1")

    assert batch.messages == (InboundMessage("!room:host", "@ann:host", "hello", "$1"),)
    assert (batch.watermark, batch.truncated) == ("s2", ("!room:host",))
    [request] = server.requests
    parsed = urllib.parse.urlsplit(request.full_url)
    assert parsed.path == "/_matrix/client/v3/sync"
    assert urllib.parse.parse_qs(parsed.query)["since"] == ["s1"]
    assert request.get_header("Authorization") == "Bearer t"


async def test_the_first_matrix_sync_only_says_where_to_start() -> None:
    server = _Homeserver(SYNC)
    adapter = MatrixMessagingInboundAdapter(url="https://m.test", token="t", opener=server)

    batch = await adapter.receive(None)

    assert (batch.messages, batch.watermark) == ((), "s2")
    assert "since" not in server.requests[0].full_url


async def test_a_refused_sync_is_an_error_and_a_cut_room_is_said() -> None:
    refused = MatrixMessagingInboundAdapter(
        url="https://m.test", token="t", opener=_Homeserver({}, 403)
    )
    with pytest.raises(RuntimeError, match="403"):
        await refused.receive("s1")
    with pytest.raises(ValueError, match="timeout"):
        MatrixMessagingInboundAdapter(url="https://m.test", token="t", timeout=0)

    logger = RecordingLogger()
    inbox = MessagingInbox(
        MatrixMessagingInboundAdapter(url="https://m.test", token="t", opener=_Homeserver(SYNC)),
        MessagingResponder(InMemoryInteractionPolicy(), InMemoryMessaging()),
        _Composer(),
        logger=logger,
        since="s1",
    )
    assert await inbox.poll() == 0
    assert [line.event for line in logger.lines] == ["messaging.inbound_truncated"]


def test_the_inbound_pieces_satisfy_their_interfaces() -> None:
    desk = _Desk()
    assert isinstance(desk.inbox, MessagingInboxInterface)
    assert isinstance(desk.inbound, InMemoryMessagingInboundInterface)
    assert isinstance(
        MatrixMessagingInboundAdapter(url="https://m.test", token="t"),
        MatrixMessagingInboundAdapterInterface,
    )
