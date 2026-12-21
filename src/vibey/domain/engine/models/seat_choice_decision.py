# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.services.seat_choice import SeatChoice


@dataclass(frozen=True, slots=True)
class SeatChoiceDecision:
    """`choice` is None exactly when nothing could be chosen; `reason` is always set, and is
    the text a router turns into `RunRouted.reason` on an unroutable result."""

    choice: SeatChoice | None
    reason: str
