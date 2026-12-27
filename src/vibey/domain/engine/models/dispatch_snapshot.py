# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class DispatchSnapshot:
    """The row a missed claim looked at. `state` is the stored text, which a newer vibey may widen."""

    state: str
    dispatch_seq: int
    run_after: datetime
    lease_expires_at: datetime | None
    deps_met: bool
