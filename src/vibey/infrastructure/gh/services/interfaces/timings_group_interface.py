# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class TimingsGroupInterface(Protocol):
    """The requests one model made on one kind of runner, and the rates they show."""

    def observed(self) -> list[Mapping[str, Any]]:
        """Every finished review request the model answered with both of its rates."""
        ...

    def timed_out(self) -> list[dict[str, Any]]:
        """Every review request that ran out of time -- its estimated prompt tokens, its
        deadline and how long it ran -- smallest prompt first."""
        ...

    def suggestion(self) -> dict[str, Any]:
        """The rates a deadline could conservatively be scaled from, and from how many
        observations; none at all below the group's minimum."""
        ...

    def as_json(self) -> dict[str, Any]:
        """Everything the group shows, for a program."""
        ...

    def render(self) -> list[str]:
        """Everything the group shows, a line each, for a person."""
        ...
