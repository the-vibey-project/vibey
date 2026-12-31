# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The provenance trailer a repository declares in `.vibey-gh.toml`.

vibey's own commits and merges run no repository hook, so the line the hook would have added
is vibey's to add; without it the branch fails the repository's provenance check."""

from __future__ import annotations

from pathlib import Path

from vibey.infrastructure.engine.services.interfaces.provenance_trailer_interface import (
    ProvenanceTrailerInterface,
)
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig


class ProvenanceTrailer(ProvenanceTrailerInterface):
    def of(self, worktree_path: Path) -> str | None:
        """The trailer declared for this checkout, or None where none is."""
        if not (worktree_path / ".vibey-gh.toml").is_file():
            return None
        try:
            return InfrastructureGhConfig.load_config(root=worktree_path).trailer
        except (OSError, ValueError):
            return None

    def signed(self, worktree_path: Path, message: str) -> str:
        trailer = self.of(worktree_path)
        return message if trailer is None else f"{message}\n\n{trailer}"
