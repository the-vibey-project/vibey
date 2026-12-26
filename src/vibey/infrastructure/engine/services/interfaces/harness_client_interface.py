# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The requester's side of the harness, whichever backend carries it. Interfaces declare; they
never consume."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class HarnessClientInterface(Protocol):
    async def request(
        self,
        *,
        cwd: Path,
        argv: Sequence[str],
        gates: Sequence[Any],
        fresh: bool,
        grant: bool = False,
        environ: Mapping[str, str],
    ) -> Any:
        """The `TestRunResult` for one command line."""
        ...

    async def submit(self, request: Any) -> Any:
        """The `TestRunResult` for one built request."""
        ...
