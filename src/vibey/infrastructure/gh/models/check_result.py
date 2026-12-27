# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CheckResult:
    """One check's result on one exact commit. `conclusion` is empty while the check has not
    finished, so an unfinished check is never mistaken for a passing one."""

    name: str
    head_sha: str
    conclusion: str = ""
