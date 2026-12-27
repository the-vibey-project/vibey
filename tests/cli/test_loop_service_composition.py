# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""One loop-service process composed per role (vibey#608), over an in-memory broker."""

import asyncio
from collections.abc import Sequence
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes.loops import FakeModelRuntime
from tests.fakes.process import FakeExecutableLocator, ScriptedProcess, ScriptedProcessSpawner
from vibey.bootstrap.engine.services.interfaces.loop_service_composition_interface import (
    LoopServiceCompositionInterface,
)
from vibey.bootstrap.engine.services.loop_service_composition import LoopServiceComposition
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.models.loop_service_not_configured import (
    LoopServiceNotConfigured,
)
from vibey.infrastructure.engine.models.loop_service_role import LoopServiceRole
from vibey.infrastructure.engine.services.loop_client import LoopClient

SOVEREIGN = Loop.SOVEREIGNLOOP
PAID = Loop.PAIDLOOP
NAMES = RunQueueNames()
ALL, ROUTER, SEAT = LoopServiceRole.ALL, LoopServiceRole.ROUTER, LoopServiceRole.SEAT


PROJECT = '[project]\nname = "loops"\n'


class Rig:
    def __init__(self, tmp_path: Path, extra: str = "") -> None:
        self.amqp = InMemoryAmqpClient()
        self.connections = 0
        self.runtime = FakeModelRuntime()
        self.spawner = ScriptedProcessSpawner({("gptossloop",): ScriptedProcess})
        self.composition = LoopServiceComposition(
            config=Config.load_config_from_string(
                f'{PROJECT}[loop_services]\nstate_dir = "{tmp_path / "state"}"\n{extra}'
            ),
            environ={"VIBEY_BUS_AMQP_URL": "amqp://u:p@h:5672/"},
            clock=SystemClock(),
            instance="host-1",
            amqp_factory=self._connect,
            runtime_factory=lambda *, base_url: self.runtime,
            spawner=self.spawner,
            locator=FakeExecutableLocator({}),
        )

    def _connect(self, settings: object) -> InMemoryAmqpClient:
        self.connections += 1
        return self.amqp

    async def consumers(self, queue: str) -> int:
        return await self.amqp.consumer_count(queue) or 0


def seat_queue(loop: Loop, seat: str) -> str:
    return NAMES.seat_queue(loop, seat)


def test_the_state_dir_is_the_configured_one_or_the_platforms() -> None:
    assert LoopServiceComposition.state_dir("/work/state", PAID) == Path("/work/state")
    assert LoopServiceComposition.state_dir("", SOVEREIGN).parts[-2:] == (
        "loop_services",
        "sovereignloop",
    )


def test_it_satisfies_its_interface_and_reads_the_drain_grace(tmp_path: Path) -> None:
    rig = Rig(tmp_path, "[loop_services.paidloop]\nsupersede_grace_seconds = 7\n")

    assert isinstance(rig.composition, LoopServiceCompositionInterface)
    assert rig.composition.grace_seconds(PAID) == 7.0


async def test_no_amqp_url_names_the_remedy() -> None:
    composition = LoopServiceComposition(
        config=Config.load_config_from_string(PROJECT),
        environ={},
        clock=SystemClock(),
        instance="host-1",
    )

    with pytest.raises(LoopServiceNotConfigured, match="export VIBEY_BUS_AMQP_URL=amqp://"):
        await composition.build(loop_id=SOVEREIGN, role=ALL, seats=(), capacity=None)
    await composition.aclose()


@pytest.mark.parametrize(
    ("role", "seats", "capacity", "message"),
    [
        (SEAT, (), None, "--role seat needs exactly one --seat"),
        (SEAT, ("a", "b"), None, "--role seat needs exactly one --seat"),
        (SEAT, ("bogus",), None, "bogus is not a declared seat of sovereignloop"),
        (ROUTER, ("bogus",), None, "--seat is only valid with --role seat"),
        (ALL, ("bogus",), None, "--seat is only valid with --role seat"),
        (ALL, (), 0, "--capacity must be at least 1"),
    ],
)
async def test_bad_usage_is_refused_before_the_broker_is_touched(
    tmp_path: Path,
    role: LoopServiceRole,
    seats: Sequence[str],
    capacity: int | None,
    message: str,
) -> None:
    rig = Rig(tmp_path)

    with pytest.raises(ValueError, match=message):
        await rig.composition.build(loop_id=SOVEREIGN, role=role, seats=seats, capacity=capacity)
    assert rig.connections == 0


MODELS = (
    "[loop_services.sovereignloop]\n"
    'models = ["qwen3:14b", "gpt-oss:20b"]\n'
    'default_model = "gpt-oss:20b"\n'
)


async def test_role_all_hosts_every_seat_and_the_default_one_consumes(tmp_path: Path) -> None:
    rig = Rig(tmp_path, MODELS)

    process = await rig.composition.build(loop_id=SOVEREIGN, role=ALL, seats=(), capacity=None)
    await process.start()

    assert await rig.consumers(NAMES.intake_queue(SOVEREIGN)) == 1
    assert await rig.consumers(NAMES.probe_queue(SOVEREIGN)) == 1
    assert await rig.consumers(seat_queue(SOVEREIGN, "gpt-oss-20b")) == 1
    assert await rig.consumers(seat_queue(SOVEREIGN, "qwen3-14b")) == 0
    await process.stop(grace_seconds=1.0)
    await rig.composition.aclose()


async def test_role_router_hosts_no_seat(tmp_path: Path) -> None:
    rig = Rig(tmp_path, MODELS)

    process = await rig.composition.build(loop_id=SOVEREIGN, role=ROUTER, seats=(), capacity=None)
    await process.start()

    assert await rig.consumers(NAMES.intake_queue(SOVEREIGN)) == 1
    assert await rig.consumers(seat_queue(SOVEREIGN, "gpt-oss-20b")) == 0
    await process.stop(grace_seconds=1.0)
    await rig.composition.aclose()


async def test_role_seat_hosts_only_its_one_seat(tmp_path: Path) -> None:
    rig = Rig(tmp_path, MODELS)

    process = await rig.composition.build(
        loop_id=SOVEREIGN, role=SEAT, seats=("qwen3:14b",), capacity=3
    )
    await process.start()

    assert await rig.consumers(seat_queue(SOVEREIGN, "qwen3-14b")) == 1
    assert await rig.consumers(NAMES.intake_queue(SOVEREIGN)) == 0
    await process.stop(grace_seconds=1.0)
    await rig.composition.aclose()


@pytest.mark.parametrize(
    ("models", "seat"), [("", "claudeloop"), ('models = ["codexloop"]\n', "codexloop")]
)
async def test_paidloop_starts_on_its_default_adapter_or_its_first_seat(
    tmp_path: Path, models: str, seat: str
) -> None:
    rig = Rig(tmp_path, f"[loop_services.paidloop]\n{models}")

    process = await rig.composition.build(loop_id=PAID, role=ALL, seats=(), capacity=None)
    await process.start()

    assert await rig.consumers(seat_queue(PAID, seat)) == 1
    await process.stop(grace_seconds=1.0)
    await rig.composition.aclose()


def request(tmp_path: Path, clock: SystemClock, **over: object) -> RunRequest:
    now = clock.now()
    fields: dict[str, object] = {
        "run_id": uuid4(),
        "loop_id": SOVEREIGN,
        "engine_id": "gptossloop",
        "route_id": None,
        "model_pin": None,
        "purpose": RunPurpose.RUN,
        "args": ("design",),
        "cwd": str(tmp_path),
        "run_dir": None,
        "supersedes": None,
        "deadline_seconds": 30,
        "start_by": now + timedelta(seconds=30),
        "capture_output": True,
        "requested_at": now,
        "caller": "test",
    }
    fields.update(over)
    return RunRequest(**fields)  # type: ignore[arg-type]


async def test_a_run_goes_through_the_router_to_the_seat_and_back(tmp_path: Path) -> None:
    rig = Rig(tmp_path, '[test_harness]\nroute_engines = "queue"\n')
    process = await rig.composition.build(loop_id=SOVEREIGN, role=ALL, seats=(), capacity=None)
    await process.start()
    clock = SystemClock()
    caller = LoopClient(amqp=rig.amqp, names=NAMES, codec=RunProtocolCodec(), clock=clock)
    await caller.start()

    result = await caller.submit_and_wait(
        request(tmp_path, clock),
        accept_wait=timedelta(seconds=10),
        run_wait=timedelta(seconds=10),
    )

    assert result.status is RunStatus.EXITED
    assert rig.spawner.spawns[0].argv == ("gptossloop", "design")
    assert rig.spawner.spawns[0].env["VIBEY_HARNESS_ROUTE"] == "queue"
    await caller.stop()
    await process.stop(grace_seconds=1.0)
    await rig.composition.aclose()


async def test_a_probe_no_seat_takes_in_time_is_answered_rejected(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    process = await rig.composition.build(loop_id=SOVEREIGN, role=ROUTER, seats=(), capacity=None)
    await process.start()
    codec = RunProtocolCodec()
    await rig.amqp.declare_queue("replies")
    probe = request(tmp_path, SystemClock(), purpose=RunPurpose.PROBE)
    probe = replace(probe, start_by=probe.requested_at)
    answered = asyncio.Event()
    bodies: list[bytes] = []

    async def collect(delivery: AmqpDeliveryInterface) -> None:
        bodies.append(delivery.body)
        await delivery.complete()
        answered.set()

    await rig.amqp.consume("replies", prefetch=1, handler=collect)
    await rig.amqp.publish(
        NAMES.runs_exchange(),
        NAMES.probe_key(SOVEREIGN),
        codec.to_bytes(probe),
        AmqpProperties(reply_to="replies", correlation_id=str(probe.run_id)),
    )
    async with asyncio.timeout(10):
        await answered.wait()

    reply = codec.from_bytes(bodies[0])
    assert isinstance(reply, RunResult)
    assert reply.status is RunStatus.REJECTED
    await process.stop(grace_seconds=1.0)
    await rig.composition.aclose()
