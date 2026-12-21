# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.hub_scope import HubScope


@dataclass(frozen=True, slots=True)
class PairingOffer:
    """A code the host is showing, the scopes a device claiming it receives, and until
    when it is good."""

    code: str
    scopes: frozenset[HubScope]
    expires_at: float
