# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of building a test-run request. Interfaces declare; they never consume."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class TestHarnessRequestBuilderInterface(Protocol):
    async def build(
        self,
        *,
        cwd: Path,
        argv: Sequence[str],
        gates: Sequence[Any],
        fresh: bool,
        grant: bool,
        environ: Mapping[str, str],
    ) -> Any:
        """The `TestRunRequest` for one command line."""
        ...
