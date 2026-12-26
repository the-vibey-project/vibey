# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The machine's one test lock is held by every process of a run (#450, 8.e, ADR-0045 section 2)."""

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from vibey.infrastructure.engine.services import machine_lock as ml
from vibey.infrastructure.engine.services.interfaces import (
    machine_lock_hold_interface,
    machine_lock_interface,
)


def _lock(tmp_path: Path) -> ml.MachineLock:
    return ml.MachineLock(tmp_path / "state" / "machine.lock", poll_seconds=0.02)


async def test_acquire_and_release_round_trip(tmp_path: Path) -> None:
    lock = _lock(tmp_path)
    hold = await lock.acquire(timeout_seconds=1, holder={"cwd": "/w"})
    assert hold is not None
    assert hold.fd > 0
    holder_file = tmp_path / "state" / "machine.lock.holder.json"
    assert json.loads(holder_file.read_text())["cwd"] == "/w"
    assert stat.S_IMODE(holder_file.stat().st_mode) == 0o600
    assert stat.S_IMODE((tmp_path / "state").stat().st_mode) == 0o700
    hold.release()
    assert not holder_file.exists()
    again = await lock.acquire(timeout_seconds=0, holder={})
    assert again is not None
    again.release()


async def test_second_acquire_times_out_while_held(tmp_path: Path) -> None:
    lock = _lock(tmp_path)
    hold = await lock.acquire(timeout_seconds=1, holder={})
    assert hold is not None
    assert await lock.acquire(timeout_seconds=0.1, holder={}) is None
    hold.release()


async def test_zero_timeout_is_a_single_try(tmp_path: Path) -> None:
    lock = ml.MachineLock(tmp_path / "machine.lock", poll_seconds=30)
    hold = await lock.acquire(timeout_seconds=0, holder={})
    assert hold is not None
    assert await lock.acquire(timeout_seconds=0, holder={}) is None
    hold.release()


async def test_lock_survives_the_parent_when_a_child_inherits_it(tmp_path: Path) -> None:
    lock = _lock(tmp_path)
    hold = await lock.acquire(timeout_seconds=1, holder={})
    assert hold is not None
    child = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(2)"], pass_fds=(hold.fd,)
    )
    try:
        os.close(hold.fd)
        assert await lock.acquire(timeout_seconds=0.3, holder={}) is None
    finally:
        child.wait()
    after = await lock.acquire(timeout_seconds=1, holder={})
    assert after is not None
    after.release()


async def test_holder_reports_pid_fields_and_liveness(tmp_path: Path) -> None:
    lock = _lock(tmp_path)
    hold = await lock.acquire(timeout_seconds=1, holder={"mode": "locked"})
    assert hold is not None
    holder = lock.holder()
    assert holder is not None
    assert holder["pid"] == os.getpid()
    assert holder["mode"] == "locked"
    assert holder["alive"] is True
    assert isinstance(holder["since"], str)
    hold.release()
    assert lock.holder() is None


def test_holder_reports_a_dead_process_and_one_it_may_not_signal(tmp_path: Path) -> None:
    lock = ml.MachineLock(tmp_path / "machine.lock")
    child = subprocess.Popen([sys.executable, "-c", ""])
    child.wait()
    holder_file = tmp_path / "machine.lock.holder.json"
    holder_file.write_text(json.dumps({"pid": child.pid}))
    assert (lock.holder() or {})["alive"] is False
    if os.geteuid() != 0:
        holder_file.write_text(json.dumps({"pid": 1}))
        assert (lock.holder() or {})["alive"] is True


@pytest.mark.parametrize(
    "content", [None, "not json", "[1]", "{}", '{"pid": "7"}', '{"pid": true}', '{"pid": 0}']
)
def test_holder_is_none_when_missing_or_malformed(tmp_path: Path, content: str | None) -> None:
    if content is not None:
        (tmp_path / "machine.lock.holder.json").write_text(content)
    assert ml.MachineLock(tmp_path / "machine.lock").holder() is None


async def test_release_is_idempotent_and_keeps_a_foreign_holder_file(tmp_path: Path) -> None:
    lock = _lock(tmp_path)
    hold = await lock.acquire(timeout_seconds=1, holder={})
    assert hold is not None
    holder_file = tmp_path / "state" / "machine.lock.holder.json"
    holder_file.write_text(json.dumps({"pid": os.getpid() + 1}))
    hold.release()
    hold.release()
    assert holder_file.exists()


async def test_release_with_no_holder_file_still_unlocks(tmp_path: Path) -> None:
    lock = _lock(tmp_path)
    hold = await lock.acquire(timeout_seconds=1, holder={})
    assert hold is not None
    (tmp_path / "state" / "machine.lock.holder.json").unlink()
    hold.release()
    again = await lock.acquire(timeout_seconds=0, holder={})
    assert again is not None
    again.release()


async def test_a_holder_that_cannot_be_written_leaves_the_lock_free(tmp_path: Path) -> None:
    lock = ml.MachineLock(tmp_path / "machine.lock")
    with pytest.raises(TypeError):
        await lock.acquire(timeout_seconds=0, holder={"bad": object()})
    again = await lock.acquire(timeout_seconds=0, holder={})
    assert again is not None
    again.release()


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores directory modes")
async def test_an_unwritable_directory_raises_oserror(tmp_path: Path) -> None:
    sealed = tmp_path / "sealed"
    sealed.mkdir(mode=0o500)
    with pytest.raises(OSError):
        await ml.MachineLock(sealed / "machine.lock").acquire(timeout_seconds=0, holder={})


async def test_lock_satisfies_its_interface(tmp_path: Path) -> None:
    lock = _lock(tmp_path)
    assert isinstance(lock, machine_lock_interface.MachineLockInterface)
    hold = await lock.acquire(timeout_seconds=1, holder={})
    assert isinstance(hold, machine_lock_hold_interface.MachineLockHoldInterface)
    hold.release()
