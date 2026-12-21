# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.managed_lock``."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.managed_lock import ManagedLock


@pytest.fixture(autouse=True)
def _reset() -> None:
    Counters._reset_counters()


def test_lock_for_process_registers_and_closes() -> None:
    renewer = MagicMock()
    with patch(
        "vibey.infrastructure.bootstrap.services.managed_lock.ManagedLock._new_auto_lock_renewer",
        return_value=renewer,
    ):
        with ManagedLock.lock_for_process(MagicMock(), MagicMock()):
            renewer.register.assert_called_once()
            renewer.close.assert_not_called()
        renewer.close.assert_called_once()
    assert Counters.counter_snapshot().get("sb_lock.renewer_started", 0) == 1


def test_lock_for_process_closes_on_exception() -> None:
    renewer = MagicMock()
    with patch(
        "vibey.infrastructure.bootstrap.services.managed_lock.ManagedLock._new_auto_lock_renewer",
        return_value=renewer,
    ):
        with pytest.raises(RuntimeError), ManagedLock.lock_for_process(MagicMock(), MagicMock()):
            raise RuntimeError("boom")
        renewer.close.assert_called_once()


def test_lock_for_process_swallows_construction_failure() -> None:
    def _bad() -> Any:
        raise RuntimeError("no AutoLockRenewer available")

    with patch(
        "vibey.infrastructure.bootstrap.services.managed_lock.ManagedLock._new_auto_lock_renewer",
        side_effect=_bad,
    ):
        # Must not raise — renewer is defensive, not a correctness gate
        with ManagedLock.lock_for_process(MagicMock(), MagicMock()):
            pass
    assert Counters.counter_snapshot().get("sb_lock.renewer_construction_failed", 0) == 1


def test_lock_for_process_close_failure_bumps_counter() -> None:
    renewer = MagicMock()
    renewer.close.side_effect = RuntimeError("close failed")
    with (
        patch(
            "vibey.infrastructure.bootstrap.services.managed_lock.ManagedLock._new_auto_lock_renewer",
            return_value=renewer,
        ),
        ManagedLock.lock_for_process(MagicMock(), MagicMock()),
    ):
        pass
    assert Counters.counter_snapshot().get("sb_lock.close_failed", 0) == 1


def test_managed_lock_context_manager() -> None:
    renewer = MagicMock()
    with patch(
        "vibey.infrastructure.bootstrap.services.managed_lock.ManagedLock._new_auto_lock_renewer",
        return_value=renewer,
    ):
        with ManagedLock(MagicMock(), MagicMock()) as lock:
            assert isinstance(lock, ManagedLock)
            renewer.register.assert_called_once()
        renewer.close.assert_called_once()


def test_managed_lock_start_idempotent() -> None:
    renewer = MagicMock()
    with patch(
        "vibey.infrastructure.bootstrap.services.managed_lock.ManagedLock._new_auto_lock_renewer",
        return_value=renewer,
    ):
        lock = ManagedLock(MagicMock(), MagicMock())
        lock.start()
        lock.start()  # idempotent — no second registration
        assert renewer.register.call_count == 1
        lock.close()
