# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ServingRecord:
    """Where a hub said it was listening, and which process said so."""

    host: str
    port: int
    pid: int
    tls: bool = False
    """Whether the hub serves its own certificate (a declared LAN) rather than plain HTTP."""
