# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.managed_lock``."""

from __future__ import annotations

import pytest

from tests.fakes.bootstrap_alerts import InMemoryLockRenewer
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.managed_lock import ManagedLock


@pytest.fixture(autouse=True)
def _reset() -> None:
    Counters._reset_counters()


def test_lock_for_process_registers_and_closes() -> None:
    renewer = InMemoryLockRenewer()
    with ManagedLock.lock_for_process("receiver", "msg", renewer_factory=renewer):
        assert renewer.registered == [("receiver", "msg", 3600)]
        assert renewer.closed == 0
    assert renewer.closed == 1
    assert Counters.counter_snapshot().get("sb_lock.renewer_started", 0) == 1


def test_lock_for_process_closes_on_exception() -> None:
    renewer = InMemoryLockRenewer()
    with (
        pytest.raises(RuntimeError),
        ManagedLock.lock_for_process("receiver", "msg", renewer_factory=renewer),
    ):
        raise RuntimeError("boom")
    assert renewer.closed == 1


def test_lock_for_process_swallows_construction_failure() -> None:
    renewer = InMemoryLockRenewer(construction_error=RuntimeError("no AutoLockRenewer available"))
    # Must not raise: the renewer is defensive, not a correctness gate.
    with ManagedLock.lock_for_process("receiver", "msg", renewer_factory=renewer):
        pass
    assert Counters.counter_snapshot().get("sb_lock.renewer_construction_failed", 0) == 1


def test_lock_for_process_close_failure_bumps_counter() -> None:
    renewer = InMemoryLockRenewer(close_error=RuntimeError("close failed"))
    with ManagedLock.lock_for_process("receiver", "msg", renewer_factory=renewer):
        pass
    assert Counters.counter_snapshot().get("sb_lock.close_failed", 0) == 1


def test_managed_lock_context_manager() -> None:
    renewer = InMemoryLockRenewer()
    with ManagedLock("receiver", "msg", renewer_factory=renewer) as lock:
        assert isinstance(lock, ManagedLock)
        assert len(renewer.registered) == 1
    assert renewer.closed == 1


def test_managed_lock_start_idempotent() -> None:
    renewer = InMemoryLockRenewer()
    lock = ManagedLock("receiver", "msg", renewer_factory=renewer)
    lock.start()
    lock.start()  # idempotent: no second registration
    assert len(renewer.registered) == 1
    lock.close()
