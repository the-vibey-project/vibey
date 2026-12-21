# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class CiAreasCommandInterface(Protocol):
    """The two commands: print a change's decision, and print one tier of one matrix job.

    A broken map widens `areas` to the full defaults and exits 0; only `matrix`, which has
    no diff to be in doubt about, reports a broken map as a failure."""

    def areas(
        self,
        *,
        base: str,
        head: str,
        event: str,
        base_ref: str,
        fmt: str,
        paths: tuple[Path, Path, Path],
        last_green: str = ...,
    ) -> int:
        """Print the decision for `base...head`; any doubt prints the full defaults.

        `last_green` is the head commit of the last green run of a skippable event: when it
        is `head` the skip decision is printed and no diff is computed."""
        ...

    def matrix(self, *, job: str, tier: str, paths: tuple[Path, Path, Path]) -> int:
        """Print `{"include": rows}` for one job at one tier."""
        ...
