# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One source object and where it landed on the target forge (#1575)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReplayedObject:
    """`target_key` is a label's or tag's name, a milestone's title, a release's tag, an issue's
    or change request's number, or a comment's or review's id on the target; `parent_key` is
    the target number of what a comment or review hangs on."""

    forge_class: str
    source_id: str
    target_key: str
    parent_key: str = ""
