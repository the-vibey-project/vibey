# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The declared seam for the shared run id (ADR-0016, sub-doctrine 9.b)."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class RunIdInterface(Protocol):
    """A validated run identifier that is safe as a single path segment."""

    @property
    def value(self) -> str: ...
