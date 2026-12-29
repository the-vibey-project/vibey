# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Protocol


class PackageManifestsInterface(Protocol):
    """Reads and writes the version in npm's and Cargo's manifests and lockfiles."""

    def owns(self, rel: str) -> bool:
        """Whether a version file is one of these."""

    def read(self, rel: str, text: str) -> str | None:
        """The version a file states, or None when it states none."""

    def write(self, rel: str, text: str, version: str) -> str:
        """The file with its own package at the version, and nothing else changed."""
