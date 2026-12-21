# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Size` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SizeInterface(Protocol):
    @staticmethod
    def enforce_size_cap(
        *, size_bytes: int, cap_bytes: int, filename: str, counter_name: str | None = ...
    ) -> None:
        """Raise :class:`OversizedAttachmentError` when ``size_bytes > cap_bytes``."""
        ...
