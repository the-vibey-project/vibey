# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RunnerLabelInterface(Protocol):
    """Which runner a review ran on, as the runner's own environment states it."""

    environment: str

    os: str

    arch: str

    name: str

    def as_json(self) -> dict[str, str]:
        """The fields that were stated, and only those."""
        ...

    def describe(self, *, with_name: bool = ...) -> str:
        """The label in words, for a person; says so when nothing was stated."""
        ...
