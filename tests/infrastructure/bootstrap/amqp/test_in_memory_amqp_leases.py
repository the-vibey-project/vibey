# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one-owner lease, in memory: two "processes" share one object, as two connections
share one broker."""

from __future__ import annotations

import asyncio

import pytest

from vibey.infrastructure.bootstrap.services.in_memory_amqp_leases import InMemoryAmqpLeases
from vibey.infrastructure.bootstrap.services.interfaces.amqp_lease_interface import (
    AmqpLeaseInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_leases_interface import (
    AmqpLeasesInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.in_memory_amqp_lease_interface import (
    InMemoryAmqpLeaseInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.in_memory_amqp_leases_interface import (
    InMemoryAmqpLeasesInterface,
)


async def test_a_held_name_cannot_be_acquired_again() -> None:
    leases = InMemoryAmqpLeases()

    held = await leases.acquire_exclusive("x")

    assert held is not None and held.name == "x" and leases.holder("x") is held
    assert await leases.acquire_exclusive("x") is None
    assert await leases.acquire_exclusive("y") is not None


async def test_release_frees_the_name_and_is_idempotent() -> None:
    leases = InMemoryAmqpLeases()
    first = await leases.acquire_exclusive("x")
    assert first is not None

    await first.release()
    second = await leases.acquire_exclusive("x")
    await first.release()  # must not evict the holder that came after

    assert second is not None and second is not first
    assert leases.holder("x") is second


async def test_loss_frees_the_name_and_wakes_the_waiter() -> None:
    leases = InMemoryAmqpLeases()
    held = await leases.acquire_exclusive("x")
    assert isinstance(held, InMemoryAmqpLeaseInterface)
    waiter = asyncio.create_task(held.wait_lost())
    await asyncio.sleep(0)
    assert not waiter.done() and not held.is_lost()

    held.simulate_loss()
    await waiter

    assert held.is_lost() and leases.holder("x") is None
    successor = await leases.acquire_exclusive("x")
    await held.release()
    assert leases.holder("x") is successor and held.is_lost()


async def test_a_released_lease_is_not_lost() -> None:
    leases = InMemoryAmqpLeases()
    held = await leases.acquire_exclusive("x")
    assert isinstance(held, InMemoryAmqpLeaseInterface)

    await held.release()
    held.simulate_loss()  # a connection that drops after release says nothing

    assert not held.is_lost()


async def test_close_releases_everything_it_acquired() -> None:
    leases = InMemoryAmqpLeases()
    taken = [await leases.acquire_exclusive(name) for name in ("x", "y")]

    await leases.close()

    assert [leases.holder(name) for name in ("x", "y")] == [None, None]
    assert not any(lease.is_lost() for lease in taken if lease is not None)
    assert await leases.acquire_exclusive("x") is not None


async def test_an_empty_name_is_refused() -> None:
    leases = InMemoryAmqpLeases()

    with pytest.raises(ValueError, match="a lease needs a name"):
        await leases.acquire_exclusive("")

    assert leases.holder("") is None


async def test_both_classes_satisfy_their_interfaces() -> None:
    leases = InMemoryAmqpLeases()
    held = await leases.acquire_exclusive("x")

    assert isinstance(leases, AmqpLeasesInterface)
    assert isinstance(leases, InMemoryAmqpLeasesInterface)
    assert isinstance(held, AmqpLeaseInterface)
