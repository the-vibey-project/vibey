# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contracts `scripts/secret_scan.py` implements. Interfaces declare; they never consume.

A *secret scanner* says where, in some text, something is shaped like a credential. A *file
lister* says which files a scan covers.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol


class SecretScannerInterface(Protocol):
    """Finds credential-shaped text without ever returning the credential."""

    def scan_text(self, path: str, text: str) -> Sequence[Any]:
        """One finding per credential-shaped run: the path, the line, and a fingerprint."""
        ...

    def scan_files(self, root: Path, paths: Sequence[str]) -> Sequence[Any]:
        """Every finding in the named files under `root`, minus what the allowlist declares."""
        ...


class FileListerInterface(Protocol):
    """Names the files a scan covers."""

    def tracked(self, root: Path) -> Sequence[str]:
        """Every file git tracks under `root`, as paths relative to it."""
        ...
