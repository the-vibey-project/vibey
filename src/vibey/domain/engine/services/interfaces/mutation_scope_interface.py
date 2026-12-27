# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MutationScope` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class MutationScopeInterface(Protocol):
    def is_path_allowed(self, path: str) -> bool: ...

    def validate_path(self, path: str) -> str: ...

    def validate_batch(self, paths: Sequence[str]) -> list[str]: ...
