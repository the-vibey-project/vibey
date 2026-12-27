# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam for taking a fresh clone to a working contributor environment (ADR-0016)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SetupStep:
    """One step's observed result.

    `status` is `done`, `unchanged`, `skipped`, `failed`, `unknown` (could not be observed) or
    `advisory` (shown, never failing setup).
    """

    name: str
    status: str
    detail: str = ""
