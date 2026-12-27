# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ZipSafety` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import zipfile
from typing import Protocol, runtime_checkable


@runtime_checkable
class ZipSafetyInterface(Protocol):
    @staticmethod
    def enforce_zip_safety_limits(
        zf: zipfile.ZipFile,
        *,
        filename: str,
        max_entries: int = ...,
        max_uncompressed_bytes: int = ...,
        counter_name: str | None = ...,
    ) -> None:
        """Raise :class:`ZipBombError` when the archive metadata exceeds limits."""
        ...
