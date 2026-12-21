# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seams of `infrastructure/media/` (ADR-0016). Interfaces declare; they never consume."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TransportResponse:
    status: int
    body: bytes
