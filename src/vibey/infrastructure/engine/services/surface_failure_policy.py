# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which failures a surface lane retries, which park, and which are final (ADR-0047 §8).

A read is never retried: the caller decides. A replayable operation is retried on transport
errors. A guarded one is retried only when nothing was sent; otherwise its outcome is unknown
and a person decides, since a retry could send the thing twice. The adapters flatten HTTP
errors into `RuntimeError` but chain the original, so the whole exception chain is read.
"""

from __future__ import annotations

import asyncio
import functools
import smtplib
import socket
import urllib.error
from collections.abc import Awaitable, Callable, Iterator
from typing import Final

from vibey.domain.engine.models.idempotency_class import IdempotencyClass
from vibey.domain.engine.models.operation_spec import OperationSpec
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.infrastructure.bootstrap.services.async_retry import AsyncRetry
from vibey.infrastructure.bootstrap.services.interfaces.async_retry_interface import (
    AsyncRetryInterface,
)
from vibey.infrastructure.engine.models.failure_verdict import FailureVerdict
from vibey.infrastructure.engine.services.interfaces.surface_failure_policy_interface import (
    SurfaceFailurePolicyInterface,
)


class SurfaceFailurePolicy(SurfaceFailurePolicyInterface):
    """Stateless: a verdict depends only on the operation and the exception chain."""

    _CHAIN_LIMIT: Final = 10

    _UNREACHED: Final = (ConnectionRefusedError, socket.gaierror)

    def classify(self, spec: OperationSpec, exc: BaseException) -> FailureVerdict:
        if isinstance(exc, KeyError | FileNotFoundError):
            return FailureVerdict.NOT_FOUND
        if spec.is_read:
            return FailureVerdict.PERMANENT
        if self.before_sent(exc):
            return FailureVerdict.RETRY
        if not self.transient(exc):
            return FailureVerdict.PERMANENT
        if spec.idempotency is IdempotencyClass.GUARDED:
            return FailureVerdict.OUTCOME_UNKNOWN
        return FailureVerdict.RETRY

    def before_sent(self, exc: BaseException) -> bool:
        return any(self._never_left(link) for link in self._chain(exc))

    def transient(self, exc: BaseException) -> bool:
        chain = tuple(self._chain(exc))
        if any(self._refused(link) for link in chain):
            return False
        return any(self._passing(link) for link in chain)

    def retry_for(
        self,
        spec: OperationSpec,
        settings: SurfacesConfig,
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> AsyncRetryInterface:
        return AsyncRetry(
            operation=f"surface.{spec.surface.value}.{spec.operation}",
            backoff_seconds=() if spec.is_read else settings.retry_backoff_seconds,
            retry_if=functools.partial(self._may_retry, spec),
            sleep=sleep,
        )

    def _may_retry(self, spec: OperationSpec, exc: BaseException) -> bool:
        return self.classify(spec, exc) is FailureVerdict.RETRY

    def _chain(self, exc: BaseException) -> Iterator[BaseException]:
        link: BaseException | None = exc
        for _ in range(self._CHAIN_LIMIT):
            if link is None:
                return
            yield link
            link = link.__cause__ or link.__context__

    def _never_left(self, link: BaseException) -> bool:
        if isinstance(link, urllib.error.HTTPError):
            return False
        if isinstance(link, urllib.error.URLError):
            return isinstance(link.reason, self._UNREACHED)
        return isinstance(link, (*self._UNREACHED, smtplib.SMTPConnectError))

    def _refused(self, link: BaseException) -> bool:
        """A 4xx other than 429: the server read the request and said no."""
        return (
            isinstance(link, urllib.error.HTTPError) and 400 <= link.code < 500 and link.code != 429
        )

    def _passing(self, link: BaseException) -> bool:
        if isinstance(link, TimeoutError | EOFError | smtplib.SMTPServerDisconnected):
            return True
        # Every other SMTP error is a refusal, though `SMTPException` is an `OSError` too.
        return isinstance(link, OSError) and not isinstance(link, smtplib.SMTPException)
