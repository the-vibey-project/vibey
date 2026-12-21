# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ForgeStateQuery` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.state_as_of import StateAsOf


@runtime_checkable
class ForgeStateQueryInterface(Protocol):
    def state(self, forge_class: str, native_id: str, as_of: str) -> StateAsOf: ...

    def issue(self, number: int, as_of: str) -> StateAsOf: ...
