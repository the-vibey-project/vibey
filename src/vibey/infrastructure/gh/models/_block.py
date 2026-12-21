# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from dataclasses import dataclass

from vibey.infrastructure.gh.models.unclosed_fence import UnclosedFence


@dataclass
class _Block:
    """The leaf block a line is inside: a fence, or an HTML block (`end` is the text that
    closes it, `None` for one a blank line closes)."""

    fence: UnclosedFence | None = None
    char: str = ""
    end: re.Pattern[str] | None = None
