# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.forge_kind import ForgeKind


@runtime_checkable
class PlatformConfigInterface(Protocol):
    kind: ForgeKind

    host: str

    repository: str

    token_env: str

    def not_adapted(self) -> str | None: ...
