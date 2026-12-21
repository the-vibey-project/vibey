# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Dependabot` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class DependabotInterface(Protocol):
    @staticmethod
    def template_actions(sources: list[Path]) -> tuple[str, ...]:
        """Every `owner/repo` action the given managed templates pin, sorted and unique."""
        ...

    @staticmethod
    def desired_config(actions: tuple[str, ...]) -> str:
        """A fresh `dependabot.yml` that keeps the bot away from the managed pins."""
        ...

    @staticmethod
    def unprotected_actions(root: Path, actions: tuple[str, ...]) -> tuple[str, ...]:
        """Which managed pins a present `dependabot.yml` leaves exposed."""
        ...

    @staticmethod
    def differs_only_in_action_pins(installed: str, rendered: str) -> bool:
        """Whether two versions of a managed workflow differ *only* in `uses:` pins."""
        ...
