# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.migrator_interface import MigratorInterface


@runtime_checkable
class PostgresMigratorInterface(MigratorInterface, Protocol):
    @property
    def lock_timeout_seconds(self) -> float: ...
