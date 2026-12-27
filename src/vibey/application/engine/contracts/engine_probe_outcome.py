# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EngineProbeOutcome:
    """What one claim-time look at an active failover did."""

    result: str
    """`idle`, `gated`, `not_due`, `probe_failed`, `handed_back`, `parked` or `error`."""
    detail: str = ""
