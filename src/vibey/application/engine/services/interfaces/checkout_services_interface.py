# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Port: a checkout's own declared services, started before its gates."""

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.gate_result import GateResult


@runtime_checkable
class CheckoutServicesInterface(Protocol):
    async def ensure(self, directory: Path) -> "GateResult | None":
        """Start this checkout's services and check they answer. None when they do, or
        none are declared; otherwise the failing result."""
        ...

    async def release(self, directory: Path) -> "GateResult | None":
        """Remove this checkout's services. None on success, or when none are declared."""
        ...
