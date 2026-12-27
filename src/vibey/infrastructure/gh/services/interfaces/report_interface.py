# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Report` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig


@runtime_checkable
class ReportInterface(Protocol):
    @property
    def ok(self) -> bool: ...

    @staticmethod
    def conventional_subject(subject: str) -> bool: ...

    @staticmethod
    def normalize_commit_message(message: str) -> str:
        """Return a Conventional Commit message without disturbing its body or trailers."""
        ...

    @staticmethod
    def normalize_provenance_message(message: str, cfg: GhConfig | None = ...) -> str:
        """Normalize a topic commit and append the configured provenance trailer."""
        ...

    @staticmethod
    def commits_with_invalid_subject(rev_range: str, cfg: GhConfig) -> list[str]: ...

    @staticmethod
    def sources(cfg: GhConfig) -> list[Path]: ...

    @staticmethod
    def header_occurrences(text: str, cfg: GhConfig) -> int: ...

    @staticmethod
    def has_header(text: str, cfg: GhConfig) -> bool: ...

    @staticmethod
    def superseded_headers(text: str, cfg: GhConfig) -> int:
        """Header lines carrying a text this project used to stamp, within the head window."""
        ...

    @staticmethod
    def replace_superseded(text: str, cfg: GhConfig) -> str:
        """Rewrite superseded header lines to the current header, in place."""
        ...

    @staticmethod
    def insert_header(text: str, cfg: GhConfig) -> str:
        """Header on line 1, or straight after a shebang if the file has one."""
        ...

    @staticmethod
    def dedupe_header(text: str, cfg: GhConfig) -> str:
        """Collapse repeated header lines within the head window down to the first."""
        ...

    @staticmethod
    def commits_missing_trailer(rev_range: str, cfg: GhConfig) -> list[str]: ...

    @staticmethod
    def check(
        cfg: GhConfig | None = ..., rev_range: str | None = ..., apply: bool = ...
    ) -> ReportInterface: ...
