# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.reference_use import ReferenceUse


@dataclass(frozen=True, slots=True)
class UnresolvedReference:
    """A file an item's verification needs that nothing provides."""

    item_id: str
    path: str
    use: ReferenceUse
    command: str
