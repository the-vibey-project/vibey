# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.async_retry``."""

from __future__ import annotations

import logging
from collections.abc import Sequence

import pytest

from vibey.infrastructure.bootstrap.services.async_retry import AsyncRetry
from vibey.infrastructure.bootstrap.services.interfaces.async_retry_interface import (
    AsyncRetryInterface,
)


class InstantSleep:
    """Records each wait it is asked for and returns at once."""

    def __init__(self) -> None:
        self.waits: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


class Flaky:
    """Raises a new ``ConnectionError`` for the first ``failures`` attempts, then answers."""

    def __init__(self, failures: int) -> None:
        self.failures = failures
        self.attempts: list[int] = []
        self.raised: list[BaseException] = []

    async def __call__(self, attempt: int) -> str:
        self.attempts.append(attempt)
        if len(self.attempts) <= self.failures:
            error = ConnectionError(f"attempt {attempt}")
            self.raised.append(error)
            raise error
        return "ok"


def _retry(
    sleep: InstantSleep,
    backoff: Sequence[float] = (1, 5, 30),
    *,
    retryable: bool = True,
) -> AsyncRetry:
    return AsyncRetry(
        operation="t.async",
        backoff_seconds=backoff,
        retry_if=lambda exc: retryable,
        sleep=sleep,
    )


async def test_waits_follow_the_backoff_list_then_succeed() -> None:
    sleep, fn = InstantSleep(), Flaky(failures=3)

    assert await _retry(sleep).call(fn) == "ok"
    assert len(fn.attempts) == 4
    assert sleep.waits == [1, 5, 30]


async def test_exhaustion_reraises_the_last_exception() -> None:
    sleep, fn = InstantSleep(), Flaky(failures=99)

    with pytest.raises(ConnectionError) as caught:
        await _retry(sleep).call(fn)

    assert len(fn.attempts) == 4
    assert caught.value is fn.raised[-1]


async def test_a_non_retryable_error_is_raised_at_once() -> None:
    sleep, fn = InstantSleep(), Flaky(failures=99)

    with pytest.raises(ConnectionError):
        await _retry(sleep, retryable=False).call(fn)

    assert fn.attempts == [1]
    assert sleep.waits == []


async def test_an_empty_backoff_tries_once() -> None:
    sleep, fn = InstantSleep(), Flaky(failures=99)

    with pytest.raises(ConnectionError):
        await _retry(sleep, backoff=()).call(fn)

    assert fn.attempts == [1]
    assert sleep.waits == []


async def test_the_attempt_number_is_passed_to_the_function() -> None:
    fn = Flaky(failures=2)

    await _retry(InstantSleep()).call(fn)

    assert fn.attempts == [1, 2, 3]


async def test_one_instance_counts_each_call_from_one() -> None:
    retry = _retry(InstantSleep())
    first, second = Flaky(failures=1), Flaky(failures=1)

    await retry.call(first)
    await retry.call(second)

    assert first.attempts == second.attempts == [1, 2]


async def test_each_retry_is_logged_at_warning(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        await _retry(InstantSleep()).call(Flaky(failures=2))

    logged = [
        record
        for record in caplog.records
        if record.name == "vibey.infrastructure.bootstrap.services.async_retry.t.async"
    ]
    assert [record.levelno for record in logged] == [logging.WARNING, logging.WARNING]


def test_the_backoff_is_kept_as_a_tuple() -> None:
    waits = [1.0, 5.0]
    retry = _retry(InstantSleep(), backoff=waits)
    waits.append(30.0)

    assert retry.backoff_seconds == (1.0, 5.0)


def test_negative_waits_and_empty_operation_are_refused() -> None:
    with pytest.raises(ValueError, match="backoff_seconds"):
        _retry(InstantSleep(), backoff=(1, -1))
    with pytest.raises(ValueError, match="operation"):
        AsyncRetry(operation="", backoff_seconds=(), retry_if=lambda exc: True)


def test_async_retry_satisfies_its_interface() -> None:
    assert isinstance(_retry(InstantSleep()), AsyncRetryInterface)
