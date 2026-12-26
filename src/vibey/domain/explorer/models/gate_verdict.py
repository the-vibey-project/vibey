# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What the gate said, and every criterion it failed."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GateVerdict:
    passed: bool
    failed: tuple[str, ...]
