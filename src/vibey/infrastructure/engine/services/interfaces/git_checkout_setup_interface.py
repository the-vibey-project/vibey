# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contract of `GitCheckoutSetup`."""

from pathlib import Path
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from vibey.application.engine.models.gate_result import GateResult


class GitCheckoutSetupInterface(Protocol):
    async def ensure(self, directory: Path, command: str) -> "GateResult | None": ...
