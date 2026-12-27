# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The latch that catches SIGTERM before anything can act on it.

Linux discards a signal sent to PID 1 while its disposition is still ``SIG_DFL`` -- it is
not queued for later. A container therefore loses any termination signal that arrives
before its process installs a handler, and the pod runs on until its grace period expires.
For a vibey worker that is two hours, and it was observed on minikube: a pod deleted 0.2s
after its container started sat through the whole window claiming jobs nobody wanted.
"""

from __future__ import annotations

import asyncio
import os
import signal
import threading

from vibey.cli.engine.services.interfaces.sigterm_latch_interface import SigtermLatchInterface
from vibey.cli.engine.services.sigterm_latch import SigtermLatch


def _deliver_sigterm() -> None:
    os.kill(os.getpid(), signal.SIGTERM)


def test_a_latch_starts_empty_and_remembers_one_signal() -> None:
    latch = SigtermLatch()
    assert not latch.fired
    assert latch.arm()
    try:
        _deliver_sigterm()
        assert latch.fired
    finally:
        latch.release()


def test_arming_twice_is_idempotent() -> None:
    """`arm()` is called at import; a second call must not reinstall or report failure."""
    latch = SigtermLatch()
    assert latch.arm()
    try:
        assert latch.arm()
    finally:
        latch.release()


def test_release_restores_the_default_disposition() -> None:
    latch = SigtermLatch()
    latch.arm()
    latch.release()
    assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL


def test_release_never_takes_the_signal_away_from_a_real_handler() -> None:
    """The regression this guard exists for.

    `release()` runs AFTER the real handler is installed, not before -- so an
    unconditional reset to `SIG_DFL` destroyed the handler it was supposed to be making
    way for. A worker pod then died on SIGTERM instead of draining, which is precisely
    the scale-in failure the latch was written to survive.
    """
    latch = SigtermLatch()
    assert latch.arm()

    def real_handler(_signum: int, _frame: object) -> None:  # pragma: no cover - identity only
        raise AssertionError("not called in this test")

    previous = signal.signal(signal.SIGTERM, real_handler)
    try:
        latch.release()
        assert signal.getsignal(signal.SIGTERM) is real_handler
    finally:
        signal.signal(signal.SIGTERM, previous)


def test_the_worker_still_drains_after_the_latch_is_released() -> None:
    """End to end, in the order `cli.main` actually does it: install the asyncio handler,
    release the latch, then deliver the signal. Before the guard this process died here
    rather than failing -- `SIG_DFL` terminates -- which is exactly how the defect
    presented under xdist, as `worker 'gw0' crashed`.
    """

    async def drain_once() -> bool:
        latch = SigtermLatch()
        latch.arm()
        drained = asyncio.Event()
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, drained.set)
        latch.release()
        _deliver_sigterm()
        # The loop's self-pipe delivers on the next turn, not inside the C handler.
        await asyncio.wait_for(drained.wait(), 1)
        return drained.is_set()

    assert asyncio.run(drain_once())


def test_releasing_a_latch_that_was_never_armed_does_nothing() -> None:
    before = signal.getsignal(signal.SIGTERM)
    SigtermLatch().release()
    assert signal.getsignal(signal.SIGTERM) is before


def test_arming_off_the_main_thread_declines_instead_of_raising() -> None:
    """Importing the CLI from a worker thread is legitimate and must not explode.

    `signal.signal` only works on the main thread. A process that cannot arm the latch
    simply keeps the old behaviour, so the refusal is reported rather than thrown.
    """
    result: list[bool] = []

    def _try() -> None:
        result.append(SigtermLatch().arm())

    thread = threading.Thread(target=_try)
    thread.start()
    thread.join()
    assert result == [False]


def test_the_latch_satisfies_its_declared_interface() -> None:
    assert isinstance(SigtermLatch(), SigtermLatchInterface)
