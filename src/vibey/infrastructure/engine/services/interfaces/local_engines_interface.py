# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LocalEngines` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class LocalEnginesInterface(Protocol):
    @staticmethod
    def parse_local_max_turns(raw: str) -> int:
        """`unlimited`, or a whole number of turns of at least 1; `ConfigError` otherwise."""
        ...

    @staticmethod
    def apply_local_max_turns(value: str, environ: MutableMapping[str, str]) -> None:
        """Checks `value` and sets `VIBEY_LOCAL_MAX_TURNS` to it: what `--local-max-turns` does."""
        ...
