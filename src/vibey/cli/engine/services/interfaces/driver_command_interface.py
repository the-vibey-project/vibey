# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, TextIO, runtime_checkable


@runtime_checkable
class DriverCommandInterface(Protocol):
    def hook(self, stdin: TextIO, config: Path | None) -> int: ...

    def probe(self, cwd: Path, config: Path | None) -> int: ...

    def status(self, cwd: Path, config: Path | None) -> int: ...

    def timer(self, cwd: Path, platform: str, out: Path, config: Path | None) -> int: ...

    def hook_config(self) -> int: ...
