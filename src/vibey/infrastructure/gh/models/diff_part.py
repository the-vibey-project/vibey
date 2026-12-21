# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DiffPart:
    """A run of a unified diff that is reviewed whole: `text` is exact lines of the diff,
    with a file's header repeated before each run of its hunks after the first. `split`
    names the files whose added hunk was split at line boundaries and has a piece here."""

    text: str
    paths: tuple[str, ...]
    split: tuple[str, ...] = ()
