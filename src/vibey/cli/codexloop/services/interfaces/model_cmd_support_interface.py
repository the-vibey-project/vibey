# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ModelCmdSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ModelCmdSupportInterface(Protocol):
    @staticmethod
    def model_cmd(ctx: Any, model: str = ..., run_id: str | None = ...) -> None:
        """Queue a model change for the next control boundary."""
        ...
