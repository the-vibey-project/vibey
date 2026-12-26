# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path
from typing import Protocol


class PaperArtifactCheckInterface(Protocol):
    """Says what is wrong inside a built channel site's paper.pdf and paper.docx."""

    def problems(self, site: Path, source: Path) -> tuple[str, ...]: ...
