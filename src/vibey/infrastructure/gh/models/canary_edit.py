# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CanaryEdit:
    """One exact replacement: `find` occurs once in the text so far and becomes `replace`.
    `planted`, on the one edit of a defect that carries it, is the text in `replace` that
    marks where the defect is."""

    find: str
    replace: str
    planted: str = ""
