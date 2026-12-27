# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class LoopProfileDeclarationInterface(Protocol):
    def name_from(self, config: Mapping[str, object]) -> str | None:
        """The loop service profile the project's `[loop_profile]` table names, if it has one."""
        ...
