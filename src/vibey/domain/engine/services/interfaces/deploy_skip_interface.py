# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The rules of the stored `[deploy] skip` setting; interfaces declare, they never consume."""

from collections.abc import Mapping
from typing import Protocol


class DeploySkipInterface(Protocol):
    @staticmethod
    def without(config: Mapping[str, object]) -> dict[str, object]:
        """`config` with `[deploy] skip` gone, and the table too if that was all it held."""
        ...
