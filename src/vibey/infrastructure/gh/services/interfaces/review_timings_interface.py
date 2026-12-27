# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.timings_report_interface import (
        TimingsReportInterface,
    )


@runtime_checkable
class ReviewTimingsInterface(Protocol):
    """Reads `vibey-gh local-review --outcome` records and reports their request timings.
    Read-only: it never writes anything."""

    def records(
        self, paths: Sequence[Path]
    ) -> tuple[list[tuple[str, Mapping[str, Any]]], list[tuple[str, str]]]:
        """`(read, skipped)`: every local-review outcome record under `paths` -- each a file,
        or a directory searched recursively for `*.json` -- by path, and every file that was
        not one, by path with the reason. A file that cannot be read, or is not a local-review
        record, is skipped and named, never guessed at."""
        ...

    def report(self, paths: Sequence[Path]) -> TimingsReportInterface:
        """The timings of every record under `paths`, grouped, with every skip named."""
        ...
