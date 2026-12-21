# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime

from vibey.domain.engine.models.failover_kind import FailoverKind


@dataclass(frozen=True, slots=True)
class FailoverRecord:
    """One record of a failover, whichever ledger holds it."""

    kind: FailoverKind
    at: datetime
    payload: Mapping[str, object] = field(default_factory=dict)
    trusted: bool = True
