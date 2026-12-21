# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Versioning` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig


@runtime_checkable
class VersioningInterface(Protocol):
    @staticmethod
    def read_version(cfg: GhConfig) -> str:
        """The working version, from the first configured version file."""
        ...

    @staticmethod
    def read_version_at(cfg: GhConfig, ref: str) -> str | None: ...

    @staticmethod
    def bump(version: str, level: str, max_major: int | None = ...) -> str:
        """The next version at `level` — `major`, `minor`, or anything else meaning patch."""
        ...

    @staticmethod
    def exceeds_cap(version: str, max_major: int | None) -> bool:
        """True when `version` itself is already above `[version] max_major`."""
        ...

    @staticmethod
    def breaking_marker(cfg: GhConfig, since: str, head: str) -> str | None:
        """The first breaking-change declaration in `since..head`, verbatim, or None."""
        ...

    @staticmethod
    def decide(cfg: GhConfig, since: str) -> tuple[str | None, str]: ...

    @staticmethod
    def owed_at(cfg: GhConfig, since: str, head: str) -> tuple[str | None, str]:
        """What `decide` would say about an arbitrary committed head — the merge-time re-derivation (#254). A promotion opened when everything was bumped can gain bump-deriving merges before it merges; the merger re-asks this question against the CURRENT head, and a non-None answer means the promotion owes a release commit and is not ready. Reads committed state only — no working tree."""
        ...

    @staticmethod
    def apply_version(
        cfg: GhConfig, new: str, *, released: date | None = ..., regenerate: bool = ...
    ) -> list[str]:
        """Write `new` into every configured version file. All of them, or the tree is inconsistent and its own validator will reject it."""
        ...

    @staticmethod
    def dev_version(cfg: GhConfig, build: str) -> str:
        """`<release>.dev<build>` — distinct per push, PEP 440 valid, and sorting before the release it anticipates, which is the correct relationship."""
        ...
