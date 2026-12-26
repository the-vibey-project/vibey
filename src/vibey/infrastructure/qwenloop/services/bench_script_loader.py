# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Build the bench script from a repository, so a bench is reproducible at a named commit."""

from __future__ import annotations

from pathlib import Path
from typing import Final

from vibey.domain.qwenloop.models.bench_script import BenchScript
from vibey.infrastructure.qwenloop.services.interfaces.bench_script_loader_interface import (
    BenchScriptLoaderInterface,
)


class BenchScriptLoader(BenchScriptLoaderInterface):
    SYSTEM: Final[str] = "You are a careful software engineer working in a git worktree."
    OPENING_FILE: Final[str] = "docs/plans/implementation-plan.md"
    OPENING_CHARS: Final[int] = 6_000
    OPENING_SUFFIX: Final[str] = "\n\nStart by stating which file you will read first."
    FILE_CHARS: Final[int] = 7_000
    # The ten files the 2026-09-22 bench read, at the paths they have today.
    BENCH_FILES: Final[tuple[str, ...]] = (
        "src/vibey/infrastructure/engine/services/local_engine_settings.py",
        "src/vibey/infrastructure/engine/services/claudeloop_local_descriptors.py",
        "src/vibey/infrastructure/engine/services/config_loader.py",
        "src/vibey/infrastructure/engine/services/cluster_preflight.py",
        "tests/infrastructure/engines/test_local_engines.py",
        "src/vibey/domain/engine/services/config.py",
        "src/vibey/bootstrap/engine/services/bootstrap_support.py",
        "src/vibey/cli/engine/controllers/main.py",
        "tests/test_bootstrap.py",
        "tests/cli/test_operational_commands.py",
    )

    def load(self, repo: Path) -> BenchScript:
        """`FileNotFoundError` names the first declared file `repo` does not hold."""
        plan = self._read(repo, self.OPENING_FILE, self.OPENING_CHARS)
        return BenchScript(
            system=self.SYSTEM,
            opening=plan + self.OPENING_SUFFIX,
            tool_results=tuple(
                (path, self._read(repo, path, self.FILE_CHARS)) for path in self.BENCH_FILES
            ),
        )

    def _read(self, repo: Path, relative: str, limit: int) -> str:
        try:
            return (repo / relative).read_text(encoding="utf-8")[:limit]
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"bench file not found: {relative}") from exc
