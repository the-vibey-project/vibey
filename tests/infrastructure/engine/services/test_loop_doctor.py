# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The loop doctor (vibey#891) over the in-memory broker: broker, routers and seats."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from tests.fakes.loops import UnreachableAmqpClient
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.models.amqp_publish_error import AmqpPublishError
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.models.loop_check import LoopCheck
from vibey.infrastructure.engine.services.in_memory_loop_client import InMemoryLoopClient
from vibey.infrastructure.engine.services.interfaces.loop_doctor_interface import (
    LoopDoctorInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_probe_client_interface import (
    LoopProbeClientInterface,
)
from vibey.infrastructure.engine.services.loop_doctor import LoopDoctor

REDACTED = "amqp://guest:***@localhost:5672/"
NAMES = RunQueueNames()
NOW = datetime(2026, 9, 22, 12, tzinfo=UTC)
SOVEREIGN = LoopCheck(Loop.SOVEREIGNLOOP, ("gpt-oss:20b",), residency=True)
TWO_MODELS = LoopCheck(Loop.SOVEREIGNLOOP, ("gpt-oss:20b", "qwen3:14b"), residency=True)
PAID = LoopCheck(Loop.PAIDLOOP, ("codexloop",), residency=False)
NO_ROUTER = (
    "loop sovereignloop: no router answered within 10s; "
    "start one with vibey loop-service --loop sovereignloop"
)


class Clock:
    def now(self) -> datetime:
        return NOW


def _answer(stdout: str | None, *, cached_at: datetime | None = None) -> RunResult:
    return RunResult(
        run_id=uuid4(),
        status=RunStatus.EXITED,
        exit_code=0,
        meta_status=None,
        started_at=None,
        finished_at=NOW,
        detail="",
        stdout=stdout,
        stderr=None,
        cached_at=cached_at,
    )


def _client(**answers: RunResult | BaseException) -> InMemoryLoopClient:
    return InMemoryLoopClient(
        clock=Clock(), probe_answers={Loop(loop): a for loop, a in answers.items()}
    )


def _doctor(
    amqp: InMemoryAmqpClient,
    client: InMemoryLoopClient,
    *loops: LoopCheck,
    timeout: timedelta = LoopDoctor.DEFAULT_PROBE_TIMEOUT,
) -> LoopDoctor:
    return LoopDoctor(
        amqp=amqp,
        redacted_url=REDACTED,
        queues=NAMES,
        client=client,
        loops=loops,
        probe_cwd="/work",
        probe_timeout=timeout,
    )


async def _ignore(delivery: AmqpDeliveryInterface) -> None:
    """Settles nothing: these consumers only have to be counted."""


async def _seat(
    amqp: InMemoryAmqpClient,
    loop: Loop,
    slug: str,
    *,
    consumers: int = 0,
    waiting: int = 0,
) -> None:
    await amqp.connect()
    queue = NAMES.seat_queue(loop, slug)
    await amqp.declare_queue(queue)
    for _ in range(consumers):
        await amqp.consume(queue, prefetch=1, handler=_ignore)
    if waiting:
        await amqp.declare_exchange("test.seats", "direct")
        await amqp.bind(queue, "test.seats", queue)
        for n in range(waiting):
            await amqp.publish("test.seats", queue, b"{}", AmqpProperties(message_id=str(n)))


async def test_unreachable_broker_is_a_single_failing_line() -> None:
    amqp, client = UnreachableAmqpClient(), _client()

    report = await _doctor(amqp, client, SOVEREIGN).check()

    assert report.lines == ("broker: unreachable (connection refused)",)
    assert not report.ok
    assert client.probes == []
    assert amqp.attempts == 1


async def test_router_answering_and_resident_seat_consumed_is_ok() -> None:
    amqp = InMemoryAmqpClient()
    await _seat(amqp, Loop.SOVEREIGNLOOP, "gpt-oss-20b", consumers=1)
    client = _client(sovereignloop=_answer("sovereignloop 3.0.0\n"))

    report = await _doctor(amqp, client, SOVEREIGN).check()

    assert report.lines == (
        f"broker: ok {REDACTED}",
        "loop sovereignloop: router answering (sovereignloop 3.0.0)",
        "seat sovereignloop.gpt-oss-20b: 0 waiting, 1 consumer(s)",
    )
    assert report.ok
    assert client.probes == [
        (Loop.SOVEREIGNLOOP, ("--version",), "/work", timedelta(seconds=10), None)
    ]
    assert not client.started


async def test_silent_router_fails_and_names_the_command() -> None:
    amqp = InMemoryAmqpClient()
    await _seat(amqp, Loop.SOVEREIGNLOOP, "gpt-oss-20b", consumers=1)

    report = await _doctor(amqp, _client(), SOVEREIGN).check()

    assert NO_ROUTER in report.lines
    assert report.failed == (NO_ROUTER,)


async def test_an_unroutable_probe_reads_as_a_silent_router() -> None:
    client = _client(sovereignloop=AmqpPublishError("unroutable"))

    report = await _doctor(InMemoryAmqpClient(), client, SOVEREIGN).check()

    assert NO_ROUTER in report.lines
    assert not report.ok


async def test_idle_non_resident_sovereign_seat_is_not_a_fault() -> None:
    amqp = InMemoryAmqpClient()
    await _seat(amqp, Loop.SOVEREIGNLOOP, "gpt-oss-20b", consumers=1)
    await _seat(amqp, Loop.SOVEREIGNLOOP, "qwen3-14b", waiting=3)
    client = _client(sovereignloop=_answer("v"))

    report = await _doctor(amqp, client, TWO_MODELS).check()

    assert "seat sovereignloop.qwen3-14b: 3 waiting, 0 consumer(s) (not resident)" in report.lines
    assert report.ok


async def test_sovereign_loop_with_no_consuming_seat_fails() -> None:
    amqp = InMemoryAmqpClient()
    await _seat(amqp, Loop.SOVEREIGNLOOP, "gpt-oss-20b")

    report = await _doctor(amqp, _client(sovereignloop=_answer("v")), SOVEREIGN).check()

    assert report.lines[-2:] == (
        "seat sovereignloop.gpt-oss-20b: 0 waiting, 0 consumer(s) (not resident)",
        "loop sovereignloop: no seat host consumes; "
        "start one with vibey loop-service --loop sovereignloop",
    )
    assert not report.ok


async def test_paid_seat_without_a_host_fails() -> None:
    amqp = InMemoryAmqpClient()
    await _seat(amqp, Loop.PAIDLOOP, "codexloop")
    client = _client(paidloop=_answer("v"))

    report = await _doctor(amqp, client, PAID).check()

    assert report.lines[-2:] == (
        "seat paidloop.codexloop: 0 waiting, 0 consumer(s)",
        "seat paidloop.codexloop: no seat host; start one with vibey loop-service --loop paidloop",
    )
    assert not report.ok
    assert client.probes[0][4] == "codexloop"


async def test_more_than_one_consumer_on_a_seat_fails_citing_8c() -> None:
    amqp = InMemoryAmqpClient()
    await _seat(amqp, Loop.SOVEREIGNLOOP, "gpt-oss-20b", consumers=2)

    report = await _doctor(amqp, _client(sovereignloop=_answer("v")), SOVEREIGN).check()

    at = report.lines.index("seat sovereignloop.gpt-oss-20b: 0 waiting, 2 consumer(s)")
    assert report.lines[at + 1] == (
        "seat sovereignloop.gpt-oss-20b: 2 consumers; "
        "sub-doctrine 8.c allows a single instance per model"
    )
    assert report.failed == (report.lines[at + 1],)


async def test_an_undeclared_seat_queue_reads_as_zero_and_stays_undeclared() -> None:
    amqp = InMemoryAmqpClient()

    report = await _doctor(amqp, _client(sovereignloop=_answer("v")), SOVEREIGN).check()

    assert (
        "seat sovereignloop.gpt-oss-20b: 0 waiting, 0 consumer(s) (not declared yet)"
        in report.lines
    )
    assert not report.ok
    await amqp.connect()
    queue = NAMES.seat_queue(Loop.SOVEREIGNLOOP, "gpt-oss-20b")
    assert await amqp.queue_depth(queue) is None


async def test_the_router_line_marks_a_cached_answer_and_keeps_80_characters() -> None:
    cached = _answer("sovereignloop 3.0.0\nmore\n", cached_at=datetime(2026, 9, 22, 11, tzinfo=UTC))

    async def router(answer: RunResult) -> str:
        report = await _doctor(
            InMemoryAmqpClient(), _client(sovereignloop=answer), SOVEREIGN
        ).check()
        return report.lines[1]

    assert await router(cached) == (
        "loop sovereignloop: router answering (sovereignloop 3.0.0) "
        "(cached 2026-09-22T11:00:00+00:00)"
    )
    assert await router(_answer("x" * 120)) == (
        "loop sovereignloop: router answering (" + "x" * 80 + ")"
    )
    assert await router(_answer(None)) == "loop sovereignloop: router answering ()"


async def test_the_probe_timeout_is_printed_and_passed() -> None:
    client = _client()

    report = await _doctor(
        InMemoryAmqpClient(), client, SOVEREIGN, timeout=timedelta(seconds=2.5)
    ).check()

    assert "within 2.5s" in report.lines[1]
    assert client.probes[0][3] == timedelta(seconds=2.5)


def test_the_doctor_and_the_client_satisfy_their_interfaces() -> None:
    client = _client()
    doctor = _doctor(InMemoryAmqpClient(), client, SOVEREIGN)

    assert isinstance(doctor, LoopDoctorInterface)
    assert isinstance(client, LoopProbeClientInterface)
    assert doctor.loops == (SOVEREIGN,)
    assert doctor.probe_cwd == "/work"
