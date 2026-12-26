# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from vibey.infrastructure.gh.models.paper_error import PaperError
from vibey.infrastructure.gh.services.interfaces.revision_reader_interface import (
    RevisionReaderInterface,
)


class RevisionReader(RevisionReaderInterface):
    """Reads a revision's identity and commit time from the git checkout it renders from.

    The one place the paper pipeline touches git, so the CLI stays a flag parser and a
    test can hand the renderer a fixed revision instead of a repository.
    """

    def __init__(
        self, root: Path, *, run: Callable[..., subprocess.CompletedProcess[str]] | None = None
    ) -> None:
        self._root = root
        self._run = run

    def read(self, revision: str = "HEAD") -> tuple[str, str, int]:
        try:
            done = (self._run or subprocess.run)(
                ["git", "log", "-1", "--format=%H%x09%ct", revision],
                cwd=self._root,
                check=True,
                capture_output=True,
                text=True,
            )
        except (OSError, subprocess.CalledProcessError) as error:
            raise PaperError(
                f"cannot read revision {revision!r} from git in {self._root}: {error}"
            ) from error
        sha, _, stamp = done.stdout.strip().partition("\t")
        if not sha or not stamp.isdigit():
            raise PaperError(f"git returned no commit for revision {revision!r} in {self._root}")
        committed = datetime.fromtimestamp(int(stamp), UTC)
        return sha, committed.strftime("%Y-%m-%dT%H:%M:%SZ"), int(stamp)
