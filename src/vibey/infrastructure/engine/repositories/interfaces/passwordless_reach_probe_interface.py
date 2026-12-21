# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PasswordlessReachProbe` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.passwordless_reach_finding import (
        PasswordlessReachFinding,
    )


@runtime_checkable
class PasswordlessReachProbeInterface(Protocol):
    def endpoints(self, dsn: str) -> tuple[tuple[str, int], ...]: ...

    def roles(self, dsn: str) -> tuple[str, ...]: ...

    def database(self, dsn: str) -> str: ...

    async def probe(self, dsn: str) -> PasswordlessReachFinding: ...
