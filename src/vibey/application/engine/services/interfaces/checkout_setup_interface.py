# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Port: a declared setup step, run before a checkout's gates."""

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.gate_result import GateResult


@runtime_checkable
class CheckoutSetupInterface(Protocol):
    async def ensure(self, directory: Path, command: str) -> "GateResult | None":
        """Run `command` in `directory` unless it already succeeded for this checkout at
        its current commit. None when the checkout is ready; otherwise the failing result."""
        ...
