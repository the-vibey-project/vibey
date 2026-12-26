# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class MeasureConfigLoaderInterface(Protocol):
    """`[measure]` from a `vibey.toml` that may not exist, with `VIBEY_MEASURE_*` overlaid."""

    def load(self, path: Path, environ: Mapping[str, str] = ...) -> Any: ...
