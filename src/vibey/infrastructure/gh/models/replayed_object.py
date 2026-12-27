# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One source object and where it landed on the target forge (#1575)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReplayedObject:
    """`target_key` is a label's name, an issue's number or a comment's id on the target;
    `parent_key` is the target number of the issue a comment hangs on."""

    forge_class: str
    source_id: str
    target_key: str
    parent_key: str = ""
