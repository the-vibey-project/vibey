# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Panther` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.repositories.interfaces.http_session_factory_interface import (
        HttpSessionFactoryInterface,
    )
    from vibey.infrastructure.bootstrap.services.interfaces.panther_search_client_interface import (
        PantherSearchClientInterface,
    )


@runtime_checkable
class PantherInterface(Protocol):
    @staticmethod
    def make_panther_handler(
        session_factory: HttpSessionFactoryInterface | None = None,
    ) -> logging.Handler | None: ...

    @staticmethod
    def make_panther_search_client(
        session_factory: HttpSessionFactoryInterface | None = None,
    ) -> PantherSearchClientInterface | None: ...
