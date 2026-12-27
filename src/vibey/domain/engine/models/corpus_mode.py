# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from enum import StrEnum


class CorpusMode(StrEnum):
    """Whether DESIGN research reads the local corpus. `shadow` records the packet and feeds
    nothing to any model (ADR-0139)."""

    OFF = "off"
    SHADOW = "shadow"
