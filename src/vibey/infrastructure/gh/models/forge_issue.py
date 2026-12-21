# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ForgeIssue:
    """A forge issue. On GitHub, pull requests are also issues; on others, they are distinct.
    This noun captures the commonality: a number, a title, and a body.
    """

    number: int
    title: str = ""
    body: str = ""
    state: str = ""
