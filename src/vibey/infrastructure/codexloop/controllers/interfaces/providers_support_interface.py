# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ProvidersSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ProvidersSupportInterface(Protocol):
    @staticmethod
    def build_client(provider: str, *, base_url: str | None = ...) -> Any: ...

    @staticmethod
    def client_class_for_provider(provider: str) -> type: ...

    @staticmethod
    def surface_roots_for_provider(provider: str) -> tuple[str, ...] | None:
        """Return restricted roots, or ``None`` for the full OpenAI tree."""
        ...
