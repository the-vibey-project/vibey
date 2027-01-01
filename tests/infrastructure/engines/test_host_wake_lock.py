# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Holding the host awake while a job runs (Selah #54)."""

import asyncio
import os

import pytest

from vibey.infrastructure.engine.services.host_wake_lock import HostWakeLock


class _Child:
    def __init__(self) -> None:
        self.killed = False
        self.waited = False

    def terminate(self) -> None:
        self.killed = True

    async def wait(self) -> int:
        self.waited = True
        return 0


class _Spawner:
    def __init__(self, error: OSError | None = None) -> None:
        self.argvs: list[tuple[str, ...]] = []
        self.child = _Child()
        self._error = error

    async def __call__(self, *argv: str, **_: object) -> _Child:
        self.argvs.append(argv)
        if self._error is not None:
            raise self._error
        return self.child


def _lock(spawn: _Spawner, **kwargs: object) -> HostWakeLock:
    return HostWakeLock(spawn=spawn, which=lambda _: "/usr/bin/caffeinate", **kwargs)  # type: ignore[arg-type]


async def test_the_host_is_held_awake_for_as_long_as_the_job_runs() -> None:
    spawn = _Spawner()

    with pytest.raises(asyncio.CancelledError):
        async with _lock(spawn, platform="darwin", environ={}).held():
            assert not spawn.child.killed
            raise asyncio.CancelledError

    assert spawn.argvs == [("/usr/bin/caffeinate", "-i", "-w", str(os.getpid()))]
    assert spawn.child.killed and spawn.child.waited


@pytest.mark.parametrize(
    ("platform", "environ"), [("linux", {}), ("darwin", {"VIBEY_KEEP_AWAKE": "0"})]
)
async def test_nothing_is_started_elsewhere_or_when_declared_off(
    platform: str, environ: dict[str, str]
) -> None:
    spawn = _Spawner()

    async with _lock(spawn, platform=platform, environ=environ).held():
        pass

    assert spawn.argvs == []


async def test_a_host_that_cannot_be_held_still_runs_the_job() -> None:
    spawn = _Spawner(OSError("no"))
    ran = False

    async with _lock(spawn, platform="darwin", environ={}).held():
        ran = True

    async with HostWakeLock(spawn=spawn, which=lambda _: None, platform="darwin").held():
        pass

    assert ran and len(spawn.argvs) == 1
