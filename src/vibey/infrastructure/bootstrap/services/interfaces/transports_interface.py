# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Transports` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class TransportsInterface(Protocol):
    @staticmethod
    def register_transport(name: str, factory: Any, *, replace: bool = ...) -> None:
        """Register a transport factory under ``name``."""
        ...

    @staticmethod
    def enable_transport(name: str) -> bool:
        """Attach the transport's handler to the root logger. Idempotent."""
        ...

    @staticmethod
    def disable_transport(name: str) -> bool:
        """Detach (and close) the transport's handler. Idempotent."""
        ...

    @staticmethod
    def list_transports() -> dict[str, dict[str, Any]]:
        """Return ``{name: {"registered": True, "enabled": bool}}`` for all transports."""
        ...

    @staticmethod
    def configure_transports(
        *,
        console: bool | None = ...,
        app_insights: bool | None = ...,
        sumo_logic: bool | None = ...,
        panther: bool | None = ...,
        file: bool | None = ...,
        blob: bool | None = ...,
        sql: bool | None = ...,
        nosql: bool | None = ...,
        adx: bool | None = ...,
        event_hubs: bool | None = ...,
    ) -> None:
        """Enable/disable the ten built-in transports. Idempotent and re-runnable."""
        ...
