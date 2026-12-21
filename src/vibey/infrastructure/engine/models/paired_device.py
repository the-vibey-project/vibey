# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.hub_scope import HubScope


@dataclass(frozen=True, slots=True)
class PairedDevice:
    """One device the host paired: its id, the name it gave, its scopes and its key."""

    device_id: str
    name: str
    scopes: frozenset[HubScope]
    key: str
    paired_at: float
