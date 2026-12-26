# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SumoLogicHandler` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import logging
from typing import Protocol, runtime_checkable

from vibey.infrastructure.bootstrap.repositories.interfaces.http_session_factory_interface import (
    HttpSessionFactoryInterface,
)


@runtime_checkable
class SumoLogicHandlerInterface(Protocol):
    @staticmethod
    def make_sumo_logic_handler(
        session_factory: HttpSessionFactoryInterface | None = None,
    ) -> logging.Handler | None: ...
