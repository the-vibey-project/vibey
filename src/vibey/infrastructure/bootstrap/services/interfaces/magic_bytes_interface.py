# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MagicBytes` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class MagicBytesInterface(Protocol):
    @staticmethod
    def classify_bytes(content: bytes, *, allowed: tuple[Any, ...] = ...) -> Any:
        """Match the leading bytes against the signature table."""
        ...

    @staticmethod
    def extension_matches_kind(filename: str, kind: Any) -> bool:
        """Audit helper — is the filename's extension consistent with the bytes?"""
        ...
