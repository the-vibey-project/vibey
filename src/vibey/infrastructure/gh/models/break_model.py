# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BreakModel:
    """One place a snapshot stopped being what its manifest and its seals say it is.

    `forge_class` is the class file it was found in, or `manifest` for the manifest itself.
    `line` is the 1-based line of a record that fails its own checks, and `None` when the
    break is about a file as a whole (a removed last line, a missing file, a stale manifest).
    `kind` is one of `forge_snapshot.BREAK_KINDS`; `detail` is a sentence a person can act on.
    """

    forge_class: str
    line: int | None
    kind: str
    detail: str
