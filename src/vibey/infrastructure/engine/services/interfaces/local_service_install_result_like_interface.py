# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.local_service_status_like_interface import (
        LocalServiceStatusLikeInterface,
    )


@runtime_checkable
class LocalServiceInstallResultLikeInterface(Protocol):
    @property
    def ok(self) -> bool: ...

    @property
    def changed(self) -> bool: ...

    @property
    def detail(self) -> str: ...

    @property
    def status(self) -> LocalServiceStatusLikeInterface: ...
