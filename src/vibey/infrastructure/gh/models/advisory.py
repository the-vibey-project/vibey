# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam for the dependency-advisory gate and its declared exceptions (vibey ADR-0016)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Advisory:
    """One advisory as `npm audit --json` reports it against one package.

    `id` is the GitHub advisory id (`GHSA-...`) when the report's URL carries one, and the
    URL itself otherwise -- an advisory without a GHSA id can be reported, never excepted.
    """

    id: str
    package: str
    severity: str
    title: str
    url: str
    range: str
