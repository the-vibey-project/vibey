# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of the in-run coverage gates. Interfaces declare; they never consume."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CoverageGatesInterface(Protocol):
    async def check(
        self,
        *,
        cwd: Path,
        data_file: Path,
        gates: Sequence[Any],
        env: Mapping[str, str],
    ) -> tuple[Any, ...]:
        """One `GateReport` per `CoverageGate`, in order."""
        ...
