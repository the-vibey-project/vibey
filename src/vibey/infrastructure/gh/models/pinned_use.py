# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PinnedUse:
    """One `uses:` reference already pinned to a commit: where it is, and what it stands for.

    `ref` is the name the trailing `# <ref>` comment gives (`v4`, `release/v1`), the thing a
    refresh asks the forge about; `None` when the line has no comment to read one from.
    """

    path: Path
    line: int
    action: str
    sha: str
    ref: str | None
