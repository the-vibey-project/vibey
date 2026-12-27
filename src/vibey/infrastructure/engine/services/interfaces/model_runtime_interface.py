# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The model runtime seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ModelRuntimeInterface(Protocol):
    """Which models the local runtime holds, and unloading one (ADR-0046 §4)."""

    @property
    def base_url(self) -> str:
        """The runtime's endpoint."""
        ...

    async def loaded(self) -> tuple[str, ...] | None:
        """The resident models; None when the runtime is unreachable or not Ollama."""
        ...

    async def unload(self, model: str) -> bool:
        """True when the runtime accepted the unload."""
        ...
