# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The probe consumer answers without thrashing the resident model (#583)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from tests.fakes.loops import FakeProbeConsumer, InMemoryLoopMeasurementLog
from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.interfaces.probe_cache_interface import (
    ProbeCacheInterface,
)
from vibey.infrastructure.engine.services.interfaces.probe_consumer_interface import (
    ProbeConsumerInterface,
)
from vibey.infrastructure.engine.services.probe_cache import ProbeCache
from vibey.infrastructure.engine.services.probe_consumer import ProbeConsumer

NOW = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
REPLIES = "caller.replies"
NAMES = RunQueueNames()
CODEC = RunProtocolCodec()


class _Clock:
    def __init__(self) -> None:
        self.instant = NOW

    def now(self) -> datetime:
        self.instant += timedelta(seconds=1)
        return self.instant


class _Rig:
    def __init__(self, loop_id: Loop = Loop.SOVEREIGNLOOP) -> None:
        self.loop_id = loop_id
        self.amqp = InMemoryAmqpClient()
        self.calls: list[RunRequest] = []
        self.saturated = False
        self.resident = "gpt-oss:20b"
        self.log = InMemoryLoopMeasurementLog()
        self.consumer = ProbeConsumer(
            loop_id=loop_id,
            amqp=self.amqp,
            names=NAMES,
            codec=CODEC,
            submit=self.submit,
            resident_model=lambda: self.resident,
            cache=ProbeCache(),
            clock=_Clock(),
            measurements=self.log,
        )

    async def submit(self, request: RunRequest) -> RunResult:
        if self.saturated:
            raise EngineQueueSaturated(NOW, "no seat accepted the probe")
        self.calls.append(request)
        return _result(request)

    async def start(self) -> "_Rig":
        await self.amqp.connect()
        await self.amqp.declare_queue(REPLIES)
        await self.consumer.start()
        return self

    async def send(self, body: bytes, *, reply_to: str | None = REPLIES) -> None:
        await self.amqp.publish(
            NAMES.runs_exchange(),
            NAMES.probe_key(self.loop_id),
            body,
            AmqpProperties(reply_to=reply_to),
        )

    async def probe(self, request: RunRequest) -> RunResult:
        await self.send(CODEC.to_bytes(request))
        reply = await self.amqp.get(REPLIES)
        assert reply is not None
        assert reply.properties.correlation_id == str(request.run_id)
        result = CODEC.from_bytes(reply.body)
        assert isinstance(result, RunResult)
        return result


def _result(request: RunRequest) -> RunResult:
    return RunResult(
        run_id=request.run_id,
        status=RunStatus.EXITED,
        exit_code=0,
        meta_status=None,
        started_at=NOW,
        finished_at=NOW,
        detail="",
        stdout=None,
        stderr=None,
        cached_at=None,
    )


def _request(
    loop_id: Loop = Loop.SOVEREIGNLOOP,
    *,
    model_pin: str | None = "qwen3-coder:30b",
    engine_id: str = "sovereignloop",
    purpose: RunPurpose = RunPurpose.PROBE,
) -> RunRequest:
    return RunRequest(
        run_id=uuid4(),
        loop_id=loop_id,
        engine_id=engine_id,
        route_id=None,
        model_pin=model_pin,
        purpose=purpose,
        args=("doctor",),
        cwd="/work/repo",
        run_dir=None,
        supersedes=None,
        deadline_seconds=60,
        start_by=NOW + timedelta(minutes=5),
        capture_output=True,
        requested_at=NOW,
        caller="doctor",
    )


async def test_the_first_probe_of_a_model_runs_and_a_later_one_is_cached() -> None:
    rig = await _Rig().start()
    first = await rig.probe(_request())
    second_request = _request()
    second = await rig.probe(second_request)
    assert len(rig.calls) == 1
    assert first.cached_at is None
    assert second.run_id == second_request.run_id
    assert second.cached_at is not None and second.cached_at > NOW
    assert [m.outcome for m in rig.log.records] == ["ran:exited", "cached:exited"]


async def test_a_probe_of_the_resident_model_always_runs() -> None:
    rig = await _Rig().start()
    for _ in range(2):
        await rig.probe(_request(model_pin="gpt-oss:20b"))
    assert len(rig.calls) == 2


async def test_a_paid_probe_always_runs() -> None:
    rig = await _Rig(Loop.PAIDLOOP).start()
    for _ in range(2):
        await rig.probe(_request(Loop.PAIDLOOP, engine_id="claudeloop", model_pin=None))
    assert len(rig.calls) == 2


async def test_a_refused_probe_is_answered_rejected_and_never_cached() -> None:
    rig = await _Rig().start()
    rig.saturated = True
    refused = await rig.probe(_request())
    assert (refused.status, refused.detail) == (RunStatus.REJECTED, "no seat accepted the probe")
    assert rig.log.records[-1].outcome == "refused:rejected"
    rig.saturated = False
    await rig.probe(_request())
    assert len(rig.calls) == 1


async def test_a_non_probe_or_unreadable_message_is_ignored() -> None:
    rig = await _Rig().start()
    for body in (CODEC.to_bytes(_request(purpose=RunPurpose.RUN)), b"not json"):
        await rig.send(body)
    assert rig.calls == []
    assert await rig.amqp.get(REPLIES) is None
    assert await rig.amqp.queue_depth(NAMES.probe_queue(rig.loop_id)) == 0


async def test_a_probe_with_no_reply_to_still_runs_and_is_acknowledged() -> None:
    rig = await _Rig().start()
    await rig.send(CODEC.to_bytes(_request()), reply_to=None)
    assert len(rig.calls) == 1
    assert await rig.amqp.queue_depth(NAMES.probe_queue(rig.loop_id)) == 0


async def test_stop_cancels_the_consumer() -> None:
    rig = await _Rig().start()
    await rig.consumer.stop()
    await rig.consumer.stop()
    await rig.send(CODEC.to_bytes(_request()))
    assert rig.calls == []


async def test_the_cache_starts_empty_and_the_seams_are_satisfied() -> None:
    cache, request = ProbeCache(), _request()
    assert cache.ever_probed("claudeloop", None) is False
    cache.record("claudeloop", None, _result(request))
    assert cache.ever_probed("claudeloop", None) is True
    assert cache.get("claudeloop", None) == _result(request)
    assert isinstance(cache, ProbeCacheInterface)
    assert isinstance(_Rig().consumer, ProbeConsumerInterface)
    fake = FakeProbeConsumer()
    assert isinstance(fake, ProbeConsumerInterface)
    await fake.start()
    assert fake.started
    await fake.stop()
    assert not fake.started
