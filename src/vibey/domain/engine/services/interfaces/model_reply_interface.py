# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Declares `ModelReply`: one JSON object out of a model's reply."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ModelReplyInterface(Protocol):
    def object(self, text: str) -> dict[str, object]: ...
