# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TokenBucket` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class TokenBucketInterface(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def budget(self) -> float: ...

    def consume(self, n: float = ...) -> bool: ...

    def wait_seconds(self, n: float = ...) -> float: ...

    def snapshot(self) -> dict[str, Any]: ...
