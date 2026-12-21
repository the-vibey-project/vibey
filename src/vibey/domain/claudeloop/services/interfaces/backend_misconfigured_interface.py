# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Contracts for Claude-domain values introduced by backend-capacity work."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class BackendMisconfiguredInterface(Protocol):
    reason: str

    detail: str

    def describe(self) -> str: ...
