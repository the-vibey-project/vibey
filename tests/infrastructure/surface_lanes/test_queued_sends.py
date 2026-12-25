# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one-way ports, served by their surface lanes (draft ADR-0047 §7)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import pytest

from tests.fakes.surface_lanes import RecordingSurfaceLaneClient
from vibey.application.engine.services.interfaces.email_port_interface import EmailPortInterface
from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)
from vibey.application.engine.services.interfaces.siem_port_interface import SiemPortInterface
from vibey.application.engine.services.interfaces.sms_port_interface import SmsPortInterface
from vibey.domain.engine.models.surface_lane_unavailable import SurfaceLaneUnavailable
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.services.surface_args_codec import SurfaceArgsCodec
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.infrastructure.engine.services.queued_email import QueuedEmail
from vibey.infrastructure.engine.services.queued_messaging import QueuedMessaging
from vibey.infrastructure.engine.services.queued_siem import QueuedSiem
from vibey.infrastructure.engine.services.queued_sms import QueuedSms

Send = Callable[[RecordingSurfaceLaneClient, str | None], Awaitable[None]]

SENDS: list[tuple[Send, SurfaceName, str, dict[str, object]]] = [
    (
        lambda client, key: QueuedEmail(client).send_email("a@b.c", "s", "b", idempotency_key=key),
        SurfaceName.EMAIL,
        "send_email",
        {"to_addr": "a@b.c", "subject": "s", "body": "b"},
    ),
    (
        lambda client, key: QueuedSms(client).send_sms("+1", "m", idempotency_key=key),
        SurfaceName.SMS,
        "send_sms",
        {"phone_number": "+1", "message": "m"},
    ),
    (
        lambda client, key: QueuedMessaging(client).send_message("c", "m", idempotency_key=key),
        SurfaceName.MESSAGING,
        "send_message",
        {"channel_id": "c", "message": "m"},
    ),
    (
        lambda client, key: QueuedSiem(client).send_event("i", {"n": 1}, idempotency_key=key),
        SurfaceName.SIEM,
        "send_event",
        {"index": "i", "event": {"n": 1}},
    ),
]


@pytest.mark.parametrize("key", ["one", None])
@pytest.mark.parametrize(("send", "surface", "operation", "arguments"), SENDS)
async def test_each_send_is_one_lane_call_with_its_key(
    send: Send,
    surface: SurfaceName,
    operation: str,
    arguments: dict[str, object],
    key: str | None,
) -> None:
    client = RecordingSurfaceLaneClient()
    client.script[(surface, operation)] = ["ignored"]

    result = await send(client, key)

    assert result is None
    assert client.calls == [(surface, operation, arguments, key)]
    spec = SurfaceCatalogue().get(surface, operation)
    assert set(SurfaceArgsCodec().to_wire(spec, arguments)) == set(arguments)


async def test_send_event_copies_the_event() -> None:
    client = RecordingSurfaceLaneClient()
    event: dict[str, object] = {"n": 1}

    await QueuedSiem(client).send_event("i", event)
    event["n"] = 2

    assert client.calls[0][2]["event"] == {"n": 1}


@pytest.mark.parametrize(("send", "surface", "operation", "arguments"), SENDS)
async def test_an_unavailable_lane_propagates(
    send: Send, surface: SurfaceName, operation: str, arguments: dict[str, object]
) -> None:
    client = RecordingSurfaceLaneClient()
    error = SurfaceLaneUnavailable(surface.value, "the broker refused the request")
    client.script[(surface, operation)] = [error]

    with pytest.raises(SurfaceLaneUnavailable) as raised:
        await send(client, None)

    assert raised.value is error


def test_queued_sends_satisfy_their_ports() -> None:
    client = RecordingSurfaceLaneClient()
    email: EmailPortInterface = QueuedEmail(client)
    sms: SmsPortInterface = QueuedSms(client)
    messaging: MessagingPortInterface = QueuedMessaging(client)
    siem: SiemPortInterface = QueuedSiem(client)

    assert isinstance(email, EmailPortInterface)
    assert isinstance(sms, SmsPortInterface)
    assert isinstance(messaging, MessagingPortInterface)
    assert isinstance(siem, SiemPortInterface)
