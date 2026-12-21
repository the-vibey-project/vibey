# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol, TypeVar, runtime_checkable

T = TypeVar("T")


@runtime_checkable
class TransportRetryInterface(Protocol):
    """A bounded retry of a model call whose transport failed or whose model stayed busy."""

    retries: int

    backoff_seconds: float

    def run(self, call: Callable[[], Any]) -> tuple[Any, int]:
        """`call()`'s result and the attempts it took. A transport failure, or a model that
        stayed busy (`model_busy`), is retried up to `retries` times after a doubling backoff
        and then raised as `ReviewRefused` coded `model_timeout`, `model_unreachable` or
        `model_busy`; anything else -- a request slow on its own input included -- is raised
        as it came."""
        ...
