# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SessionRegistry` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.session_registry_listing import SessionRegistryListing
    from vibey.domain.engine.services.interfaces.session_principal_interface import (
        SessionPrincipalInterface,
    )


@runtime_checkable
class SessionRegistryInterface(Protocol):
    def record(self, digest: str, principal: SessionPrincipalInterface) -> None: ...

    def find(self, digest: str) -> SessionPrincipalInterface | None: ...

    def entries(self) -> SessionRegistryListing: ...

    def forget(self, digest: str) -> bool: ...
