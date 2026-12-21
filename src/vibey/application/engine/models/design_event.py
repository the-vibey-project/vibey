# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.provenance import Provenance


@dataclass(frozen=True, slots=True)
class DesignEvent:
    kind: EventKind
    provenance: Provenance
    produced_at: datetime
    payload: Mapping[str, object]
