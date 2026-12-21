# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seams for adapting a local-service class to the install stack (ADR-0016).

Mirrors `vibey/infrastructure/local_service_installer.py`. The `*Like` Protocols are
structural: `PostgresLocalService` and its status and result types satisfy them without
naming them, so every such class (PostgreSQL today, RabbitMQ next) joins through one adapter.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LocalServiceStatusLikeInterface(Protocol):
    @property
    def ready(self) -> bool: ...

    @property
    def installed(self) -> bool: ...

    @property
    def detail(self) -> str: ...
