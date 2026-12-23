# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which failures a lane retries, which park, and which are final (ADR-0047 §8)."""

from __future__ import annotations

import asyncio
import smtplib
import socket
import urllib.error
from email.message import Message

import pytest

from vibey.domain.engine.models.idempotency_class import IdempotencyClass
from vibey.domain.engine.models.operation_spec import OperationSpec
from vibey.domain.engine.models.reply_mode import ReplyMode
from vibey.domain.engine.models.result_kind import ResultKind
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.infrastructure.engine.models.failure_verdict import FailureVerdict
from vibey.infrastructure.engine.models.redis_error import RedisError
from vibey.infrastructure.engine.services.interfaces.surface_failure_policy_interface import (
    SurfaceFailurePolicyInterface,
)
from vibey.infrastructure.engine.services.surface_failure_policy import SurfaceFailurePolicy

POLICY = SurfaceFailurePolicy()
RETRY, UNKNOWN, PERMANENT, MISSING = (
    FailureVerdict.RETRY,
    FailureVerdict.OUTCOME_UNKNOWN,
    FailureVerdict.PERMANENT,
    FailureVerdict.NOT_FOUND,
)


def _spec(idempotency: IdempotencyClass) -> OperationSpec:
    return OperationSpec(
        surface=SurfaceName.CACHE,
        operation="set",
        params=(),
        reply=ReplyMode.ANSWER,
        idempotency=idempotency,
        result=ResultKind.NONE,
    )


def _chained(outer: BaseException, cause: BaseException) -> BaseException:
    """`outer`, as raised `from` `cause` by an adapter that flattens its transport errors."""
    outer.__cause__ = cause
    return outer


def _http(code: int) -> BaseException:
    error = urllib.error.HTTPError("http://forge.invalid", code, "no", Message(), None)
    return _chained(RuntimeError("request failed"), error)


@pytest.mark.parametrize(
    ("error", "read", "replayable", "guarded"),
    [
        (KeyError("k"), MISSING, MISSING, MISSING),
        (FileNotFoundError("f"), MISSING, MISSING, MISSING),
        (_http(503), PERMANENT, RETRY, UNKNOWN),
        (_http(429), PERMANENT, RETRY, UNKNOWN),
        (_http(404), PERMANENT, PERMANENT, PERMANENT),
        (urllib.error.URLError(ConnectionRefusedError()), PERMANENT, RETRY, RETRY),
        (urllib.error.URLError(socket.gaierror()), PERMANENT, RETRY, RETRY),
        (urllib.error.URLError("reset"), PERMANENT, RETRY, UNKNOWN),
        (socket.gaierror(), PERMANENT, RETRY, RETRY),
        (smtplib.SMTPConnectError(421, b"x"), PERMANENT, RETRY, RETRY),
        (TimeoutError(), PERMANENT, RETRY, UNKNOWN),
        (smtplib.SMTPServerDisconnected(), PERMANENT, RETRY, UNKNOWN),
        (asyncio.IncompleteReadError(b"", 1), PERMANENT, RETRY, UNKNOWN),
        (_chained(RedisError("x"), ConnectionResetError()), PERMANENT, RETRY, UNKNOWN),
        (RedisError("redis error: WRONGTYPE"), PERMANENT, PERMANENT, PERMANENT),
        (RuntimeError("Kannel rejected the message: …"), PERMANENT, PERMANENT, PERMANENT),
        (smtplib.SMTPRecipientsRefused({}), PERMANENT, PERMANENT, PERMANENT),
        (smtplib.SMTPAuthenticationError(535, b"x"), PERMANENT, PERMANENT, PERMANENT),
        # A 4xx anywhere settles it, whatever wraps or follows it.
        (_chained(TimeoutError(), _http(403)), PERMANENT, PERMANENT, PERMANENT),
    ],
)
def test_classification_table(
    error: BaseException,
    read: FailureVerdict,
    replayable: FailureVerdict,
    guarded: FailureVerdict,
) -> None:
    expected = {
        IdempotencyClass.READ: read,
        IdempotencyClass.OVERWRITE: replayable,
        IdempotencyClass.NATIVE: replayable,
        IdempotencyClass.GUARDED: guarded,
    }

    assert {kind: POLICY.classify(_spec(kind), error) for kind in IdempotencyClass} == expected


def test_an_error_raised_while_handling_a_transport_error_counts() -> None:
    wrapped = RuntimeError("while cleaning up")
    wrapped.__context__ = ConnectionRefusedError()

    assert POLICY.before_sent(wrapped)


def test_the_chain_walk_is_bounded() -> None:
    loop = RuntimeError("loop")
    loop.__cause__ = loop
    far: BaseException = ConnectionRefusedError()
    for _ in range(10):
        far = _chained(RuntimeError("wrapper"), far)

    assert not POLICY.before_sent(loop) and not POLICY.transient(loop)
    assert not POLICY.before_sent(far)
    assert far.__cause__ is not None and POLICY.before_sent(far.__cause__)


def test_retry_for_a_read_never_waits() -> None:
    retry = POLICY.retry_for(_spec(IdempotencyClass.READ), SurfacesConfig())

    assert retry.backoff_seconds == ()


def test_retry_for_an_overwrite_uses_the_configured_waits() -> None:
    settings = SurfacesConfig(retry_backoff_seconds=(2, 3))

    retry = POLICY.retry_for(_spec(IdempotencyClass.OVERWRITE), settings)

    assert retry.backoff_seconds == (2, 3)


@pytest.mark.parametrize(("code", "attempts"), [(503, 4), (404, 1)])
async def test_the_retry_retries_transient_and_stops_on_permanent(code: int, attempts: int) -> None:
    waited: list[float] = []
    made: list[int] = []

    async def sleep(seconds: float) -> None:
        waited.append(seconds)

    async def operation(attempt: int) -> None:
        made.append(attempt)
        raise _http(code)

    retry = POLICY.retry_for(_spec(IdempotencyClass.NATIVE), SurfacesConfig(), sleep=sleep)
    with pytest.raises(RuntimeError, match="request failed"):
        await retry.call(operation)

    assert len(made) == attempts
    assert waited == [1, 5, 30][: attempts - 1]


def test_policy_satisfies_its_interface() -> None:
    assert isinstance(POLICY, SurfaceFailurePolicyInterface)
