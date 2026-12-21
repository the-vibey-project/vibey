# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FieldRule:
    name: str
    required: bool = True
    type: type | tuple[type, ...] = str
    non_empty: bool = True
    pattern: str | None = None
    forbidden_substrings: tuple[str, ...] = ()
    forbidden_prefixes: tuple[str, ...] = ()
    required_prefix: str | None = None
