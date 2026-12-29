# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam of `scripts/c_client_package.py`."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol


class CClientPackageInterface(Protocol):
    """Assembles the C and C++ client's release archives and fills in its recipes."""

    def archive(self, libraries: Path, system: str, arch: str, out: Path) -> Path:
        """One platform's archive, from the libraries cargo built."""

    def recipes(self, archives: Path, base_url: str, out: Path) -> list[Path]:
        """The vcpkg port and Conan recipe for the archives in a folder."""
