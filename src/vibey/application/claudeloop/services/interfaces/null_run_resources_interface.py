# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_NullRunResources` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class NullRunResourcesInterface(Protocol):
    def apply_mutate(
        self, *, action: str, kind: str, value: str, name: str | None = ...
    ) -> dict[str, Any]: ...

    def gateway_payload(self) -> dict[str, Any]: ...

    def set_permission_mode(self, mode: str) -> None: ...

    def set_cwd(self, path: str) -> None: ...
