# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

from vibey.infrastructure.gh.models.model_busy import ModelBusy
from vibey.infrastructure.gh.models.model_too_slow import ModelTooSlow
from vibey.infrastructure.gh.models.review_refused import ReviewRefused
from vibey.infrastructure.gh.services.interfaces.transport_retry_interface import (
    TransportRetryInterface,
)
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome

T = TypeVar("T")


@dataclass(frozen=True)
class TransportRetry(TransportRetryInterface):
    """One bounded retry, with backoff, for a model that could not be reached, timed out, or
    stayed busy.

    PR #1241's review gave no verdict because the local model "timed out" once, and a
    human was asked to review a change the lane would have reviewed a minute later. Only
    the transport is retried, and a model that was serving other work (`ModelBusy`) --
    never a refusal, a truncated prompt or an unusable answer, which would only say the
    same thing again, and never a request that started on a free slot and ran past its
    deadline (`ModelTooSlow`), which at temperature 0 would run the same way again.
    `retries` further attempts, each after `backoff_seconds` doubled per attempt already
    made, and then the failure stands, named, with the number of attempts it took.

    Not `vibey_bootstrap`'s retry, which ADR-0017 would otherwise prefer: vibey-gh declares
    no dependencies and `vibey_bootstrap` itself depends on vibey-gh, so it cannot be
    imported here -- a gap in the dependency direction, not a preference. `sleep` is the
    seam; `None` means `time.sleep`, looked up when called. (`TransportRetryInterface`, by
    shape: a frozen dataclass cannot inherit a protocol's read-only properties.)
    """

    retries: int = 1
    backoff_seconds: float = 30.0
    sleep: Callable[[float], None] | None = None

    def __post_init__(self) -> None:
        if type(self.retries) is not int or self.retries < 0:
            raise ValueError("retries must be a whole number, never negative")
        if self.backoff_seconds < 0:
            raise ValueError("backoff_seconds must not be negative")

    @staticmethod
    def code(error: BaseException) -> str:
        """`model_timeout` for a call that ran out of time, `model_unreachable` otherwise."""
        reason = getattr(error, "reason", None)
        if isinstance(error, TimeoutError) or isinstance(reason, TimeoutError):
            return ReviewOutcome.MODEL_TIMEOUT
        return ReviewOutcome.MODEL_UNREACHABLE

    def run(self, call: Callable[[], T]) -> tuple[T, int]:
        """`call()`'s result and the attempts it took, or `ReviewRefused` naming the last
        transport failure and every attempt made."""
        from vibey.infrastructure.gh.services.local_review import LocalReview

        attempt = 0
        while True:
            attempt += 1
            try:
                return call(), attempt
            except ModelTooSlow as slow:
                # Never retried, but counted: this attempt was made.
                slow.attempts = attempt
                raise
            except LocalReview.retried_errors() as error:
                if attempt > self.retries:
                    attempts = f"{attempt} attempt{'s' if attempt > 1 else ''}"
                    if isinstance(error, ModelBusy):
                        raise ReviewRefused(
                            f"{error} ({attempts})", code=error.code, attempts=attempt
                        ) from error
                    raise ReviewRefused(
                        f"local model unreachable or timed out: {error} ({attempts})",
                        code=self.code(error),
                        attempts=attempt,
                    ) from error
                (self.sleep or time.sleep)(self.backoff_seconds * 2 ** (attempt - 1))
