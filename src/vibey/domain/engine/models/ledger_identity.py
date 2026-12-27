# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.event_kind import EventKind


@dataclass(frozen=True)
class LedgerIdentity:
    """What one ledger entry is about: the payload ``field`` that names it, its ``value``,
    and the ``kinds`` that speak about the same thing (a finding is raised and resolved)."""

    field: str
    value: str
    kinds: frozenset[EventKind]
