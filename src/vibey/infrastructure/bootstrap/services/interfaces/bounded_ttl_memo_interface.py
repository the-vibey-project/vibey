# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BoundedTtlMemo` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, TypeVar, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.memo_stats import MemoStats

K = TypeVar("K", contravariant=True)
V = TypeVar("V")


@runtime_checkable
class BoundedTtlMemoInterface(Protocol[K, V]):
    def get(self, key: K) -> V | None: ...

    def put(self, key: K, value: V, *, ttl_seconds: float | None = None) -> None: ...

    def delete(self, key: K) -> None: ...

    def clear(self) -> None: ...

    def stats(self) -> MemoStats: ...

    def __len__(self) -> int: ...
