# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.reference_use import ReferenceUse


@dataclass(frozen=True, slots=True)
class FileReference:
    """One checkout-relative path a command names, and what it does with it."""

    path: str
    use: ReferenceUse
