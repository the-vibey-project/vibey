# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TomlTrustedTableWriter` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class TomlTrustedTableWriterInterface(Protocol):
    def write_table(self, path: Path, table: str, values: Mapping[str, object]) -> None: ...

    def render_table(self, table: str, values: Mapping[str, object]) -> str: ...
