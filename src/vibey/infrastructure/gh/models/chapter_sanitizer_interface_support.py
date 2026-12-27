# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence


class ChapterSanitizerInterfaceSupport:
    """The contract for turning a rendered documentation page into book-safe markup."""

    Attributes = Sequence[tuple[str, str | None]]
