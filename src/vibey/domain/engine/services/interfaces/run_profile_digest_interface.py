# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Protocol, runtime_checkable


@runtime_checkable
class RunProfileDigestInterface(Protocol):
    """A digest of an `isolation` record and an `engine_environment` record."""

    def digest(self, isolation: object, engine_environment: object) -> str:
        """The same for equal declarations; an absent one equals its default."""
        ...
