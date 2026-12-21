# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts for building a model-driven child process's environment.

Mirrors `vibey/infrastructure/process/child_environment.py` (ADR-0016). Interfaces
declare; they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ForbiddenEnvironmentInterface(Protocol):
    """Names no allow-list may admit, whatever it declares."""

    prefixes: tuple[str, ...]

    markers: tuple[str, ...]

    def forbids(self, name: str) -> bool:
        """Whether `name` may never reach a child."""
        ...

    def forbids_prefix(self, prefix: str) -> bool:
        """Whether a declared prefix could admit a forbidden name."""
        ...

    def grants_overlay(self, name: str) -> bool:
        """Whether vibey's own overlay may set `name` although no allow-list may admit it."""
        ...

    def refusal(self, entry: str) -> str:
        """Why a declared `entry` (`NAME`, or `PREFIX*`) is refused, naming it."""
        ...
