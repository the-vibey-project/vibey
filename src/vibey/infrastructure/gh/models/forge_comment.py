# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ForgeComment:
    """A comment on a change request or an issue. `id` is the forge's own identifier, kept
    opaque: GitHub alone has two (a database id and a node id) and each API wants one."""

    id: str
    author: str
    body: str
