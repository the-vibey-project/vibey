# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DocsConfig:
    """`[docs]`: the Documentation surface (sovereign default: BookStack)."""

    url: str | None = None
    token_id: str | None = None
    token_secret: str | None = None
    book_id: int | None = None
