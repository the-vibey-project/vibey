# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from pathlib import Path


@runtime_checkable
class PlatformConfigInterface(Protocol):
    kind: str

    host: str

    repository: str

    token_env: str

    declared: bool

    hosted_origin_hosts: tuple[str, ...]

    @staticmethod
    def declaration_note_for(root: Path) -> str: ...

    @staticmethod
    def not_adapted(kind: str) -> str: ...
