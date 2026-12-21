# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class StoreProbe:
    """What one probe of a run input store found (`vibey doctor`'s `run-inputs` line): whether it
    answered as a store should, and the words that say so. Never a credential."""

    reachable: bool
    detail: str
