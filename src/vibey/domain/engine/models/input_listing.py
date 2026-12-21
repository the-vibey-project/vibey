# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.services.run_input import RunInput


@dataclass(frozen=True, slots=True)
class InputListing:
    """A project's run inputs in the order they were added, and how many index lines could not
    be read (a torn last line after a crash, say) and were skipped rather than raised."""

    items: tuple[RunInput, ...]
    skipped: int
