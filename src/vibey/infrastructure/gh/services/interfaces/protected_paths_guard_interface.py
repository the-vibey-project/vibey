# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.protected_paths_interface import (
    ProtectedPathsInterface,
)


@runtime_checkable
class ProtectedPathsGuardInterface(ProtectedPathsInterface, Protocol):
    def touched(self, patterns: Sequence[str], paths: Iterable[str]) -> tuple[str, ...]: ...

    def parse_listing(self, text: str) -> tuple[tuple[str, ...], int]: ...

    def refusal(self, pr: Mapping[str, Any], patterns: Sequence[str]) -> str | None: ...
