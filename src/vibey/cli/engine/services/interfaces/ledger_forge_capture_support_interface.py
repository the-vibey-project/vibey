# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerForgeCaptureSupport` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LedgerForgeCaptureSupportInterface(Protocol):
    @staticmethod
    def ledger_forge_capture(
        forge: str = ...,
        repo: str | None = ...,
        classes: str | None = ...,
        since: str | None = ...,
        per_page: int = ...,
        clock_skew: float = ...,
        as_json: bool = ...,
    ) -> None:
        """Capture the forge's state into the ledger."""
        ...
