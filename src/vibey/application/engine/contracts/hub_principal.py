# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.hub_scope import HubScope


@dataclass(frozen=True, slots=True)
class HubPrincipal:
    """Who is asking the hub (ADR-0067): the name its actions are recorded under, and the
    scopes it holds. The host's own local token is one principal; each paired device is
    another. Holding no scope is the default and permits nothing."""

    name: str
    scopes: frozenset[HubScope] = frozenset()
