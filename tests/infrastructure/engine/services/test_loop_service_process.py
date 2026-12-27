# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One loop-service process composes exactly its role's components (#584)."""

import asyncio
from typing import Any

import pytest

from tests.fakes.loops import (
    FakeControlConsumer,
    FakeDeadLetterReplier,
    FakeLoopRouter,
    FakeLoopServiceProcess,
    FakeProbeConsumer,
    FakeResidentScheduler,
    FakeSeatHost,
)
from vibey.infrastructure.engine.models.loop_service_role import LoopServiceRole
from vibey.infrastructure.engine.services.interfaces.loop_service_process_interface import (
    LoopServiceProcessInterface,
)
from vibey.infrastructure.engine.services.loop_service_process import LoopServiceProcess

ALL, ROUTER, SEAT = LoopServiceRole.ALL, LoopServiceRole.ROUTER, LoopServiceRole.SEAT


def _parts(role: LoopServiceRole) -> dict[str, Any]:
    hosted = role is not SEAT
    seats = {"gpt-oss-20b": FakeSeatHost(), "qwen3-coder-30b": FakeSeatHost()}
    return {
        "role": role,
        "router": FakeLoopRouter() if hosted else None,
        "dead_letters": FakeDeadLetterReplier() if hosted else None,
        "control": FakeControlConsumer() if hosted else None,
        "probes": FakeProbeConsumer() if hosted else None,
        "scheduler": FakeResidentScheduler() if role is ALL else None,
        "seats": {
            ALL: seats,
            ROUTER: {},
            SEAT: {"gpt-oss-20b": FakeSeatHost()},
        }[role],
    }


@pytest.mark.parametrize(
    "change",
    [
        {"router": None},
        {"dead_letters": None},
        {"control": None},
        {"probes": None},
        {"scheduler": None},
        {"seats": {}},
    ],
)
def test_all_role_requires_every_component(change: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="^--role all needs"):
        LoopServiceProcess(**{**_parts(ALL), **change})


@pytest.mark.parametrize(
    "change",
    [{"router": None}, {"scheduler": FakeResidentScheduler()}, {"seats": {"a": FakeSeatHost()}}],
)
def test_router_role_needs_its_consumers_and_forbids_seats(change: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="^--role router needs"):
        LoopServiceProcess(**{**_parts(ROUTER), **change})


@pytest.mark.parametrize(
    "change",
    [
        {"seats": {"a": FakeSeatHost(), "b": FakeSeatHost()}},
        {"seats": {}},
        {"router": FakeLoopRouter()},
        {"scheduler": FakeResidentScheduler()},
    ],
)
def test_seat_role_requires_exactly_one_seat_and_nothing_else(change: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="^--role seat needs"):
        LoopServiceProcess(**{**_parts(SEAT), **change})


async def test_all_role_leaves_consuming_to_the_scheduler_and_drains_every_seat() -> None:
    parts = _parts(ALL)
    process = LoopServiceProcess(**parts)
    await process.start()
    assert parts["scheduler"].started and parts["router"].started
    assert [h.calls for h in parts["seats"].values()] == [["declare"], ["declare"]]
    task = asyncio.create_task(process.run_forever())
    await asyncio.sleep(0)
    assert not task.done()
    await process.stop(2.0)
    await asyncio.wait_for(task, 1)
    assert [h.stops for h in parts["seats"].values()] == [[2.0], [2.0]]


async def test_router_role_starts_and_stops_its_consumers() -> None:
    parts = _parts(ROUTER)
    process = LoopServiceProcess(**parts)
    await process.start()
    consumers = [parts["dead_letters"], parts["control"], parts["probes"]]
    assert all(c.started for c in consumers)
    task = asyncio.create_task(process.run_forever())
    await asyncio.sleep(0)
    assert not task.done()
    await process.stop(5.0)
    await asyncio.wait_for(task, 1)
    assert not any(c.started for c in consumers)
    assert parts["router"].stopped


async def test_seat_role_consumes_its_one_seat_and_drains_it() -> None:
    parts = _parts(SEAT)
    host = parts["seats"]["gpt-oss-20b"]
    process = LoopServiceProcess(**parts)
    await process.start()
    assert host.calls == ["declare", "consume"]
    task = asyncio.create_task(process.run_forever())
    await asyncio.sleep(0)
    assert not task.done()
    await process.stop(3.0)
    await asyncio.wait_for(task, 1)
    assert host.stops == [3.0]


async def test_the_process_and_its_fake_satisfy_the_interface() -> None:
    assert isinstance(LoopServiceProcess(**_parts(SEAT)), LoopServiceProcessInterface)
    fake = FakeLoopServiceProcess()
    assert isinstance(fake, LoopServiceProcessInterface)
    await fake.start()
    await fake.stop(1.0)
    await fake.run_forever()
    assert fake.calls == ["start", "stop:1.0", "run_forever"]
