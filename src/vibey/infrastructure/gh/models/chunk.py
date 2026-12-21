# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    document: str  # repository-relative source path
    anchor: str  # the heading line this chunk begins at ("" for a preamble)
    start_line: int  # 1-based line of the heading (or 1 for a preamble)
    sha256: str  # hash of the chunk's exact text
    text_lines: int
