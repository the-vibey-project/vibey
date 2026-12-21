# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SessionSweepReport:
    """What a sweep of the session registry did (SP-LOOPS Phase 6, Task 7; R4): the principals
    whose expired entries it removed, by name, how many live entries it kept, and the entries it
    could not read and so left, each named by path and why."""

    removed: tuple[str, ...]
    kept: int
    refused: tuple[str, ...]
