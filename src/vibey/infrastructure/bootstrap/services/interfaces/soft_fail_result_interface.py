# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SoftFailResult` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SoftFailResultInterface[T](Protocol):
    @staticmethod
    def soft_fail_with(
        fn: Callable[..., T],
        *args: Any,
        fallback: T,
        catch: type[BaseException] | tuple[type[BaseException], ...] = ...,
        operation: str,
        alert_severity: str | None = ...,
        counter_name: str | None = ...,
        fallback_fn: Callable[[BaseException], T] | None = ...,
        re_raise_unrecoverable: bool = ...,
        **kwargs: Any,
    ) -> SoftFailResultInterface[T]:
        """Call ``fn(*args, **kwargs)``; soft-fail with ``fallback`` on caught error."""
        ...

    @staticmethod
    def soft_fail(
        *,
        operation: str,
        catch: type[BaseException] | tuple[type[BaseException], ...] = ...,
        alert_severity: str | None = ...,
        counter_name: str | None = ...,
        re_raise_unrecoverable: bool = ...,
    ) -> AbstractContextManager[dict[str, Any]]:
        """Context-manager form of :func:`soft_fail_with`."""
        ...
