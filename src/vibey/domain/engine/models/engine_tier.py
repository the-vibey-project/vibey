# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class EngineTier(StrEnum):
    """Who the engine answers to. LOCAL runs on hardware the operator owns and
    costs nothing per token; PAID runs on a vendor's account."""

    LOCAL = "local"
    PAID = "paid"
