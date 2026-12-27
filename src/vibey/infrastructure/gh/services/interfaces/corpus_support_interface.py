# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CorpusSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.corpus_index import CorpusIndex
    from vibey.infrastructure.gh.models.gh_config import GhConfig


@runtime_checkable
class CorpusSupportInterface(Protocol):
    @staticmethod
    def index_path(cfg: GhConfig) -> Path:
        """Where the index lives: `[documentation] corpus_index`, relative to the root."""
        ...

    @staticmethod
    def build(cfg: GhConfig, documents: Sequence[str] | None = ...) -> CorpusIndex:
        """The whole index: every chunk, plus one corpus hash chaining them all."""
        ...

    @staticmethod
    def write(cfg: GhConfig, out: Path | None = ...) -> Path:
        """Deterministic bytes: same corpus, same file, byte for byte."""
        ...

    @staticmethod
    def check(cfg: GhConfig, index_path_override: Path | None = ...) -> tuple[bool, str]:
        """Drift between the published index and the documents fails loudly (#249)."""
        ...
