# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.host_os import HostOs


@runtime_checkable
@runtime_checkable
class LocalStackCatalogueInterface(Protocol):
    def entries(self) -> tuple[Any, ...]: ...

    def keys(self) -> tuple[str, ...]: ...

    def groups(self) -> tuple[str, ...]: ...

    def get(self, key: str) -> Any: ...

    def resolve(
        self,
        host: HostOs | None,
        *,
        only: Iterable[str] = ...,
        extra: Iterable[str] = ...,
        exclude: Iterable[str] = ...,
    ) -> tuple[Any, ...]: ...
