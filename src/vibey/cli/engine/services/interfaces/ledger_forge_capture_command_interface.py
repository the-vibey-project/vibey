# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerForgeCaptureCommand` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LedgerForgeCaptureCommandInterface(Protocol):
    async def run(
        self,
        *,
        forge: str,
        repository: str | None,
        classes: list[str] | None,
        since: str | None,
        per_page: int,
        clock_skew: float,
        as_json: bool,
    ) -> None:
        """Capture `forge`'s state into the ledger and print what was appended."""
        ...
