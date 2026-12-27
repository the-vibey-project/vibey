# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The caller's side of a surface lane: publish, wait within a bound, never fall back."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import timedelta
from uuid import UUID

import pytest

from tests.fakes.observability import RecordingLogger
from tests.fakes.surface_lanes import RecordingSurfaceLaneClient
from tests.fakes.system import FakeClock
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_lane_unavailable import SurfaceLaneUnavailable
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surface_operation_parked import SurfaceOperationParked
from vibey.domain.engine.models.surface_payload_too_large import SurfacePayloadTooLarge
from vibey.domain.engine.models.surface_reply import SurfaceReply
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames
from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
    SurfaceLaneClientInterface,
)
from vibey.infrastructure.engine.services.surface_caller_scope import SurfaceCallerScope
from vibey.infrastructure.engine.services.surface_lane_client import SurfaceLaneClient
from vibey.infrastructure.engine.services.surface_lane_topology import SurfaceLaneTopology
from vibey.infrastructure.engine.services.surface_reply_router import SurfaceReplyRouter

CODEC = SurfaceProtocolCodec()
NAMES = SurfaceQueueNames()
WRITE, READ = "vibey.surface.cache", "vibey.surface.cache.read"


class Recording(InMemoryAmqpClient):
    """The in-memory broker, keeping how each request was published."""

    def __init__(self) -> None:
        super().__init__()
        self.requests: list[tuple[str, SurfaceRequest, AmqpProperties, bool, bool]] = []
        self.refusing: str | None = None

    async def declare_exchange(self, name: str, kind: str) -> None:
        if self.refusing == "declare":
            raise AmqpError("gone")
        await super().declare_exchange(name, kind)

    async def consume(
        self,
        queue: str,
        *,
        prefetch: int,
        handler: Callable[[AmqpDeliveryInterface], Awaitable[None]],
        exclusive: bool = False,
    ) -> str:
        if self.refusing == "consume":
            raise AmqpError("no reply queue")
        return await super().consume(queue, prefetch=prefetch, handler=handler, exclusive=exclusive)

    async def publish(
        self,
        exchange: str,
        routing_key: str,
        body: bytes,
        properties: AmqpProperties,
        *,
        mandatory: bool = True,
        confirm: bool = True,
    ) -> None:
        if exchange:
            if self.refusing == "publish":
                raise OSError("reset")
            request = CODEC.request_from_bytes(body)
            self.requests.append((routing_key, request, properties, mandatory, confirm))
        await super().publish(
            exchange, routing_key, body, properties, mandatory=mandatory, confirm=confirm
        )


class Responder:
    """Stands in for a lane: answers every request on a queue with one scripted reply."""

    def __init__(
        self, client: InMemoryAmqpClient, status: ReplyStatus, result: object, detail: str
    ) -> None:
        self._client, self._status, self._result, self._detail = client, status, result, detail

    async def __call__(self, delivery: AmqpDeliveryInterface) -> None:
        request = CODEC.request_from_bytes(delivery.body)
        reply = SurfaceReply(
            request_id=request.request_id,
            op_id=request.op_id,
            status=self._status,
            result=self._result,
            detail=self._detail,
            replayed=False,
            instance="lane-1",
            finished_at=request.requested_at,
        )
        reply_to = delivery.properties.reply_to
        assert reply_to is not None
        await self._client.publish(
            "",
            reply_to,
            CODEC.reply_to_bytes(reply),
            AmqpProperties(correlation_id=delivery.properties.correlation_id),
        )
        await delivery.complete()


class Harness:
    def __init__(self, settings: SurfacesConfig | None = None) -> None:
        self.amqp = Recording()
        self.settings = settings or SurfacesConfig()
        self.scope = SurfaceCallerScope(process="test:1")
        self.clock = FakeClock()
        self.router = SurfaceReplyRouter(self.amqp, logger=RecordingLogger())
        self.topology = SurfaceLaneTopology(self.amqp, NAMES, self.settings)
        ids = iter(UUID(int=n) for n in range(1, 100))
        self.client = SurfaceLaneClient(
            client=self.amqp,
            topology=self.topology,
            router=self.router,
            names=NAMES,
            settings=self.settings,
            clock=self.clock,
            caller=self.scope,
            new_id=lambda: next(ids),
        )

    async def answering(
        self,
        status: ReplyStatus = ReplyStatus.OK,
        result: object = None,
        detail: str = "",
        surface: SurfaceName = SurfaceName.CACHE,
    ) -> None:
        await self.topology.declare(surface)
        for queue in (NAMES.write_queue(surface), NAMES.read_queue(surface)):
            await self.amqp.consume(
                queue, prefetch=8, handler=Responder(self.amqp, status, result, detail)
            )


def test_client_satisfies_its_interface() -> None:
    assert isinstance(Harness().client, SurfaceLaneClientInterface)


async def test_a_read_is_published_unconfirmed_and_transient_to_the_read_queue() -> None:
    lane = Harness()
    await lane.answering(result="v")

    assert await lane.client.call(SurfaceName.CACHE, "get", {"key": "k"}) == "v"

    [(key, request, properties, mandatory, confirm)] = lane.amqp.requests
    assert (key, mandatory, confirm, properties.delivery_mode) == ("cache.read", False, False, 1)
    assert properties.message_id == properties.correlation_id == request.request_id
    assert properties.type == "surface.request" and properties.reply_to == "amq.gen-1"
    assert request.start_by - request.requested_at == timedelta(seconds=5)


async def test_an_answer_is_published_confirmed_and_persistent_and_returns_the_result() -> None:
    lane = Harness()
    await lane.answering(result="TICKET-1", surface=SurfaceName.TRACKER)

    result = await lane.client.call(
        SurfaceName.TRACKER, "create_ticket", {"title": "t", "description": "d"}
    )

    assert result == "TICKET-1"
    [(key, request, properties, mandatory, confirm)] = lane.amqp.requests
    assert (key, mandatory, confirm, properties.delivery_mode) == ("tracker", True, True, 2)
    assert request.start_by - request.requested_at == timedelta(seconds=30)


async def test_a_send_returns_after_the_confirm_without_a_reply_queue() -> None:
    lane = Harness()

    result = await lane.client.call(
        SurfaceName.MESSAGING, "send_message", {"channel_id": "c", "message": "m"}
    )

    assert result is None
    [(key, request, properties, mandatory, confirm)] = lane.amqp.requests
    assert (key, mandatory, confirm, properties.delivery_mode) == ("messaging", True, True, 2)
    assert properties.reply_to is None
    assert request.start_by - request.requested_at == timedelta(seconds=86_400)
    assert await lane.amqp.queue_depth("vibey.surface.messaging") == 1


async def test_sends_await_outcome_waits_for_the_reply() -> None:
    lane = Harness(SurfacesConfig(sends_await_outcome=True))
    await lane.answering(ReplyStatus.ERROR, detail="refused", surface=SurfaceName.MESSAGING)

    with pytest.raises(RuntimeError, match="failed in its lane: refused"):
        await lane.client.call(
            SurfaceName.MESSAGING, "send_message", {"channel_id": "c", "message": "m"}
        )

    assert lane.amqp.requests[0][2].reply_to == "amq.gen-1"


@pytest.mark.parametrize(
    ("status", "surface", "operation", "args", "raised", "message"),
    [
        (ReplyStatus.NOT_FOUND, "cache", "get", {"key": "k"}, RuntimeError, "gone"),
        (ReplyStatus.NOT_FOUND, "secrets", "get_secret", {"key": "k"}, KeyError, "gone"),
        (
            ReplyStatus.NOT_FOUND,
            "files",
            "download_file",
            {"remote_path": "p"},
            FileNotFoundError,
            "gone",
        ),
        (ReplyStatus.ERROR, "cache", "get", {"key": "k"}, RuntimeError, "cache.get failed"),
        (ReplyStatus.REJECTED, "cache", "get", {"key": "k"}, ValueError, "gone"),
        (ReplyStatus.EXPIRED, "cache", "get", {"key": "k"}, SurfaceLaneUnavailable, "start_by"),
        (ReplyStatus.PARKED, "cache", "get", {"key": "k"}, SurfaceOperationParked, "parked"),
    ],
)
async def test_each_reply_status_maps_to_its_exception(
    status: ReplyStatus,
    surface: str,
    operation: str,
    args: dict[str, object],
    raised: type[Exception],
    message: str,
) -> None:
    lane = Harness()
    await lane.answering(status, detail="gone", surface=SurfaceName(surface))

    with pytest.raises(raised, match=message):
        await lane.client.call(SurfaceName(surface), operation, args)


@pytest.mark.parametrize(
    ("refusing", "message"),
    [
        ("declare", "the bus is unreachable: gone"),
        ("publish", "refused the request: reset"),
        ("consume", "refused the request: no reply queue"),
    ],
)
async def test_a_bus_that_fails_is_unavailable(refusing: str, message: str) -> None:
    lane = Harness()
    lane.amqp.refusing = refusing

    with pytest.raises(SurfaceLaneUnavailable, match=message):
        await lane.client.call(SurfaceName.CACHE, "get", {"key": "k"})


async def test_a_full_write_queue_is_unavailable_at_once() -> None:
    lane = Harness(SurfacesConfig(write_max_length=1))
    send = {"channel_id": "c", "message": "m"}
    await lane.client.call(SurfaceName.MESSAGING, "send_message", send)

    with pytest.raises(SurfaceLaneUnavailable, match="the broker refused the request"):
        await lane.client.call(SurfaceName.MESSAGING, "send_message", send)


async def test_no_reply_within_the_bound_is_unavailable() -> None:
    lane = Harness(SurfacesConfig(read_timeout_seconds=1, operation_timeout_seconds=1))

    with pytest.raises(SurfaceLaneUnavailable, match="no reply within 3s; no lane started"):
        await lane.client.call(SurfaceName.CACHE, "get", {"key": "k"})

    lane.router.expect(str(UUID(int=1)))  # forgotten, so it can be expected again


async def test_an_oversize_request_is_refused_before_publishing() -> None:
    lane = Harness(SurfacesConfig(inline_max_bytes=10))

    with pytest.raises(SurfacePayloadTooLarge):
        await lane.client.call(SurfaceName.CACHE, "get", {"key": "k"})

    assert lane.amqp.published == []


async def test_the_caller_scope_rides_in_the_request() -> None:
    lane = Harness()
    await lane.answering(result="v")
    project = UUID(int=500)

    with lane.scope.bind(project_id=project):
        await lane.client.call(SurfaceName.CACHE, "get", {"key": "k"})

    caller = lane.amqp.requests[0][1].caller
    assert (caller.process, caller.project_id) == ("test:1", project)


async def test_the_idempotency_key_becomes_the_op_id() -> None:
    lane = Harness()
    send = {"channel_id": "c", "message": "m"}

    await lane.client.call(SurfaceName.MESSAGING, "send_message", send, idempotency_key="job:1")
    await lane.client.call(SurfaceName.MESSAGING, "send_message", send)

    keyed, fresh = (request for _, request, *_ in lane.amqp.requests)
    assert keyed.op_id == "job:1"
    assert (fresh.request_id, fresh.op_id) == (
        str(UUID(int=2)),
        str(UUID(int=3)),
    )  # a keyed call draws one id


@pytest.mark.parametrize("key", ["", "has space", "x" * 201])
async def test_a_key_outside_the_pattern_is_refused(key: str) -> None:
    lane = Harness()

    with pytest.raises(ValueError, match="idempotency_key must match"):
        await lane.client.call(SurfaceName.CACHE, "get", {"key": "k"}, idempotency_key=key)

    assert lane.amqp.published == []


async def test_ping_is_an_answered_read() -> None:
    lane = Harness()
    await lane.answering(result={"surface": "cache", "instance": "lane-1"})

    assert await lane.client.ping(SurfaceName.CACHE) == {"surface": "cache", "instance": "lane-1"}
    assert lane.amqp.requests[0][0] == "cache.read"


async def test_close_closes_the_reply_router() -> None:
    lane = Harness()
    queue = await lane.router.reply_to()

    await lane.client.close()

    assert await lane.amqp.consumer_count(queue) == 0


async def test_the_recording_client_answers_from_its_script() -> None:
    fake = RecordingSurfaceLaneClient()
    fake.script[(SurfaceName.CACHE, "get")] = ["a", KeyError("gone")]

    assert await fake.call(SurfaceName.CACHE, "get", {"key": "k"}, idempotency_key="i") == "a"
    for _ in range(2):  # the last answer repeats
        with pytest.raises(KeyError):
            await fake.call(SurfaceName.CACHE, "get", {"key": "k"})
    assert await fake.call(SurfaceName.CACHE, "delete", {"key": "k"}) is None
    assert await fake.ping(SurfaceName.CACHE) == {"surface": "cache", "instance": "fake"}
    await fake.close()

    assert fake.closed and fake.calls[0] == (SurfaceName.CACHE, "get", {"key": "k"}, "i")
