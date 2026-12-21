# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CreditsExhausted:
    """No token/time budget will fix this — the account is out of usage credits and
    requires a human to purchase more. There is no reset time by construction: waiting
    for a clock to advance can never resolve this state, only a probe that notices a
    top-up can."""

    can_purchase: bool = True
