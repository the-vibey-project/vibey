# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BinderSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class BinderSupportInterface(Protocol):
    @staticmethod
    def build_api_typer_app(*, gateway: Any = ..., provider: str = ...) -> Any:
        """Build the nested Typer app mounted at ``codexloop api``."""
        ...
