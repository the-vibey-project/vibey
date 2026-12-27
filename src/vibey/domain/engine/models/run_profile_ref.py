# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RunProfileRef:
    """What a run request says about a profile: which one, and the digest of what the caller's
    project declares. It names and checks; it sets nothing (ADR-0139)."""

    name: str
    digest: str
