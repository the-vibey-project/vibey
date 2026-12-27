# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Providers` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ProvidersInterface(Protocol):
    @staticmethod
    def build_client(provider: str) -> Any: ...

    @staticmethod
    def surface_roots_for_provider(provider: str) -> tuple[str, ...]: ...
