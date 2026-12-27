# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LoopAskCommand` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from pathlib import Path


@runtime_checkable
class LoopAskCommandInterface(Protocol):
    """Asks one schema-constrained question of sovereignloop (sub-doctrine 8.c)."""

    async def check(self, *, model: str) -> int:
        """0 when a question for `model` would be answered, 69 when nothing can answer it,
        2 when no broker is configured and 1 when the bus failed."""
        ...

    async def run(
        self,
        *,
        model: str,
        system_file: Path,
        user_file: Path,
        schema_file: Path,
        num_ctx: int,
        num_predict: int | None,
        think: str,
        timeout_seconds: int,
    ) -> int:
        """Print the answer as one JSON object. The runner's own exit code, 75 when
        saturated, 69 when unroutable, 2 on bad usage and 1 otherwise."""
        ...
