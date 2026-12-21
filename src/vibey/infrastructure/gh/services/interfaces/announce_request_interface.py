# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AnnounceRequest` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class AnnounceRequestInterface(Protocol):
    @staticmethod
    def refname(value: str) -> bool:
        """Whether git would accept `value` as a branch or tag name (12.c): `release/next` and `v/2.0.0` are names; a space, `..`, `:`, or a leading `-` or `/` is not."""
        ...
