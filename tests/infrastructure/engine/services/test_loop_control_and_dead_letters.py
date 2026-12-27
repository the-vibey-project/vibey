# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The router's process answers dead letters and routes control commands (#582)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from tests.fakes.loops import (
    FakeControlConsumer,
    FakeDeadLetterReplier,
    FakeSeatHost,
    InMemoryLoopMeasurementLog,
)
from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.measurement_subject import MeasurementSubject
from vibey.domain.engine.models.route_status import RouteStatus
from vibey.domain.engine.models.run_control import RunControl
from vibey.domain.engine.models.run_control_command import RunControlCommand
from vibey.domain.engine.models.run_progress import RunProgress
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.models.run_supersede import RunSupersede
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.control_consumer import ControlConsumer
from vibey.infrastructure.engine.services.dead_letter_replier import DeadLetterReplier
from vibey.infrastructure.engine.services.interfaces.control_consumer_interface import (
    ControlConsumerInterface,
)
from vibey.infrastructure.engine.services.interfaces.dead_letter_replier_interface import (
    DeadLetterReplierInterface,
)

NOW = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
REPLIES = "caller.replies"
LOOP = Loop.SOVEREIGNLOOP
SEAT = "gpt-oss-20b"
NAMES = RunQueueNames()
CODEC = RunProtocolCodec()


class _Clock:
    def now(self) -> datetime:
        return NOW


async def _broker() -> InMemoryAmqpClient:
    amqp = InMemoryAmqpClient()
    await amqp.connect()
    await amqp.declare_queue(REPLIES)
    await amqp.declare_queue(NAMES.intake_dead_queue(LOOP))
    await amqp.declare_queue(NAMES.seat_dead_queue(LOOP, SEAT))
    return amqp


def _replier(amqp: InMemoryAmqpClient, log: InMemoryLoopMeasurementLog) -> DeadLetterReplier:
    return DeadLetterReplier(
        loop_id=LOOP,
        amqp=amqp,
        names=NAMES,
        codec=CODEC,
        seats=(SEAT,),
        clock=_Clock(),
        measurements=log,
    )


async def _dead(
    amqp: InMemoryAmqpClient, queue: str, body: bytes, *, reply_to: str | None = REPLIES
) -> None:
    await amqp.publish("", queue, body, AmqpProperties(reply_to=reply_to, correlation_id="c-1"))


def _route_request() -> RouteRequest:
    return RouteRequest(
        route_id=uuid4(),
        loop_id=LOOP,
        project_id=uuid4(),
        candidates=(),
        pin=None,
        model_pin=None,
        min_context=None,
        requested_at=NOW,
        caller="test",
    )


def _run_request() -> RunRequest:
    return RunRequest(
        run_id=uuid4(),
        loop_id=LOOP,
        engine_id="sovereignloop",
        route_id=None,
        model_pin=None,
        purpose=RunPurpose.RUN,
        args=("run", "plan.md"),
        cwd="/work/repo",
        run_dir=None,
        supersedes=None,
        deadline_seconds=60,
        start_by=NOW + timedelta(minutes=5),
        capture_output=False,
        requested_at=NOW,
        caller="w1",
    )


async def test_a_dead_lettered_route_request_is_answered_dead_lettered() -> None:
    amqp, log = await _broker(), InMemoryLoopMeasurementLog()
    await _replier(amqp, log).start()
    request = _route_request()
    await _dead(amqp, NAMES.intake_dead_queue(LOOP), CODEC.to_bytes(request))
    reply = await amqp.get(REPLIES)
    assert reply is not None
    answer = CODEC.from_bytes(reply.body)
    assert isinstance(answer, RunRouted)
    assert (answer.status, answer.route_id) == (RouteStatus.DEAD_LETTERED, request.route_id)
    assert reply.properties.correlation_id == "c-1"
    assert await amqp.queue_depth(NAMES.intake_dead_queue(LOOP)) == 0
    assert [m.subject for m in log.records] == [MeasurementSubject.DEAD_LETTER]


async def test_a_dead_lettered_run_request_is_answered_dead_lettered() -> None:
    amqp, log = await _broker(), InMemoryLoopMeasurementLog()
    await _replier(amqp, log).start()
    request = _run_request()
    await _dead(amqp, NAMES.seat_dead_queue(LOOP, SEAT), CODEC.to_bytes(request))
    reply = await amqp.get(REPLIES)
    assert reply is not None
    answer = CODEC.from_bytes(reply.body)
    assert isinstance(answer, RunResult)
    assert (answer.status, answer.run_id) == (RunStatus.DEAD_LETTERED, request.run_id)


async def test_a_dead_letter_with_no_reply_to_is_still_acknowledged() -> None:
    amqp, log = await _broker(), InMemoryLoopMeasurementLog()
    await _replier(amqp, log).start()
    await _dead(amqp, NAMES.intake_dead_queue(LOOP), CODEC.to_bytes(_run_request()), reply_to=None)
    assert await amqp.get(REPLIES) is None
    assert await amqp.queue_depth(NAMES.intake_dead_queue(LOOP)) == 0
    assert len(log.records) == 1


async def test_a_dead_message_that_expects_no_answer_is_only_measured() -> None:
    amqp, log = await _broker(), InMemoryLoopMeasurementLog()
    await _replier(amqp, log).start()
    stray = RunControl(uuid4(), RunControlCommand.STOP, None, None)
    await _dead(amqp, NAMES.intake_dead_queue(LOOP), CODEC.to_bytes(stray))
    assert await amqp.get(REPLIES) is None
    assert [m.outcome for m in log.records] == ["RunControl"]


async def test_unreadable_dead_letter_bytes_are_acknowledged_without_a_reply() -> None:
    amqp, log = await _broker(), InMemoryLoopMeasurementLog()
    await _replier(amqp, log).start()
    await _dead(amqp, NAMES.intake_dead_queue(LOOP), b"not json")
    assert await amqp.get(REPLIES) is None
    assert await amqp.queue_depth(NAMES.intake_dead_queue(LOOP)) == 0
    assert log.records == []


async def test_stop_cancels_every_dead_letter_consumer() -> None:
    amqp, log = await _broker(), InMemoryLoopMeasurementLog()
    replier = _replier(amqp, log)
    await replier.start()
    await replier.stop()
    await replier.stop()
    for queue in (NAMES.intake_dead_queue(LOOP), NAMES.seat_dead_queue(LOOP, SEAT)):
        await _dead(amqp, queue, CODEC.to_bytes(_run_request()))
        assert await amqp.queue_depth(queue) == 1
    assert await amqp.get(REPLIES) is None


async def _control(
    hosts: dict[str, FakeSeatHost], body: bytes, *, key: str = "sovereignloop"
) -> InMemoryAmqpClient:
    amqp = InMemoryAmqpClient()
    await amqp.connect()
    consumer = ControlConsumer(loop_id=LOOP, amqp=amqp, names=NAMES, codec=CODEC, hosts=hosts)
    await consumer.start()
    await amqp.publish(NAMES.control_exchange(), key, body, AmqpProperties())
    await consumer.stop()
    await consumer.stop()
    return amqp


def _hosts() -> dict[str, FakeSeatHost]:
    return {"gpt-oss-20b": FakeSeatHost(), "qwen3-coder-30b": FakeSeatHost()}


async def test_a_control_command_reaches_the_host_that_holds_the_run() -> None:
    hosts, run_id = _hosts(), uuid4()
    hosts["gpt-oss-20b"].active = [run_id]
    command = RunControl(run_id, RunControlCommand.STOP, None, None)
    await _control(hosts, CODEC.to_bytes(command))
    assert hosts["gpt-oss-20b"].controls == [(run_id, RunControlCommand.STOP, None)]
    assert hosts["qwen3-coder-30b"].controls == []


async def test_a_control_command_tries_every_host_until_one_holds_it() -> None:
    hosts, run_id = _hosts(), uuid4()
    command = RunControl(run_id, RunControlCommand.WIND_DOWN, None, None)
    await _control(hosts, CODEC.to_bytes(command), key="all")
    assert [len(host.controls) for host in hosts.values()] == [1, 1]


async def test_a_supersede_broadcast_reaches_every_host() -> None:
    hosts = _hosts()
    command = RunControl(None, RunControlCommand.SUPERSEDE, None, RunSupersede("job-1", 2))
    await _control(hosts, CODEC.to_bytes(command))
    assert [host.lower_attempt_stops for host in hosts.values()] == [
        [("job-1", 2)],
        [("job-1", 2)],
    ]


async def test_malformed_or_foreign_control_bytes_are_acknowledged_and_ignored() -> None:
    hosts = _hosts()
    foreign = RunProgress(uuid4(), 1, "working")
    for body in (b"not json", CODEC.to_bytes(foreign)):
        await _control(hosts, body)
    assert all(not h.controls and not h.lower_attempt_stops for h in hosts.values())


async def test_the_consumers_and_their_fakes_satisfy_their_interfaces() -> None:
    amqp, log = await _broker(), InMemoryLoopMeasurementLog()
    assert isinstance(_replier(amqp, log), DeadLetterReplierInterface)
    real = ControlConsumer(loop_id=LOOP, amqp=amqp, names=NAMES, codec=CODEC, hosts={})
    assert isinstance(real, ControlConsumerInterface)
    for fake in (FakeDeadLetterReplier(), FakeControlConsumer()):
        await fake.start()
        assert fake.started
        await fake.stop()
        assert not fake.started
    assert isinstance(FakeDeadLetterReplier(), DeadLetterReplierInterface)
    assert isinstance(FakeControlConsumer(), ControlConsumerInterface)
