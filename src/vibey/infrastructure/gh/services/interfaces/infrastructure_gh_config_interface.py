# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `InfrastructureGhConfig` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig


@runtime_checkable
class InfrastructureGhConfigInterface(Protocol):
    @staticmethod
    def expand_authors(authors: tuple[str, ...], root: Path) -> tuple[str, ...]:
        """Resolve `@codeowners` in an author allowlist to the logins CODEOWNERS names."""
        ...

    @staticmethod
    def find_root(start: Path | None = ...) -> Path:
        """The project root: the nearest directory that declares one, else where `.git` lives."""
        ...

    @staticmethod
    def load_config(root: Path | None = ..., config: Path | None = ...) -> GhConfig:
        """This repository's configuration, or an alternate one describing a second distribution that the same repository publishes."""
        ...

    @staticmethod
    def normalise_actor(login: str) -> str:
        """`app/claude` and `claude[bot]` are the same account spelled two ways."""
        ...
