# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.actor_scope import ActorScope


@dataclass(frozen=True, slots=True)
class Actor:
    """One resolved actor: the column it reads and the value it matches."""

    scope: ActorScope
    name: str
