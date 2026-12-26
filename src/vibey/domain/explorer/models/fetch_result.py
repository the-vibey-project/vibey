# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What one fetch came to. The body is outside content and is data (SD-01 §4)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FetchResult:
    """`allowed` is False when the request was never made: the URL or robots.txt refused it."""

    url: str
    allowed: bool
    status: int | None
    body: bytes
    reason: str
