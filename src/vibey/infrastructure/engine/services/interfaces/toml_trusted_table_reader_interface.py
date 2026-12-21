# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TomlTrustedTableReader` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class TomlTrustedTableReaderInterface(Protocol):
    def read_table(self, path: Path, table: str) -> Mapping[str, object] | None: ...

    def read_text(self, path: Path) -> str | None:
        """The whole file as text, read the bounded way this class reads every file, or None when there is none. Raises `ConfigError` naming the file and nothing else. Not part of the application port: `TomlTrustedTableWriter` reads the file it rewrites through it."""
        ...

    @staticmethod
    def parse(path: Path, text: str) -> dict[str, object]:
        """`text` as a TOML document; `ConfigError` naming `path` when it is not one."""
        ...

    def same_file(self, first: Path, second: Path) -> bool: ...
