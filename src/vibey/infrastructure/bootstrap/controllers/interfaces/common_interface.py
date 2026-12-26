# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Common` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CommonInterface(Protocol):
    @staticmethod
    def inject_traceparent(headers: dict[str, str] | None) -> dict[str, str]: ...

    @staticmethod
    def check_ssrf(
        url: str,
        *,
        allow_private: bool = ...,
        resolver: Callable[[str, None], Iterable[Any]] | None = None,
    ) -> None: ...
