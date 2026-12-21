# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Catalogue` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.model_entry import ModelEntry


@runtime_checkable
class CatalogueInterface(Protocol):
    @classmethod
    def qwen36_27b(cls) -> ModelEntry: ...

    @classmethod
    def qwen36_35b_a3b(cls) -> ModelEntry: ...

    @classmethod
    def qwen38_27b(cls) -> ModelEntry: ...

    @classmethod
    def catalogue(cls) -> tuple[ModelEntry, ...]: ...
