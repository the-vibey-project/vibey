# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam of `default_model_selector.py`; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.model_choice import ModelChoice
    from vibey.domain.qwenloop.models.qwen_config import QwenConfig


@runtime_checkable
class DefaultModelSelectorInterface(Protocol):
    def select(self, config: QwenConfig) -> ModelChoice:
        """The model `config` runs and why; an explicit model always wins."""
        ...
