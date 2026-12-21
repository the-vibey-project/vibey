# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import socket
from typing import TYPE_CHECKING

from vibey.infrastructure.engine.controllers.interfaces.local_names_interface import (
    LocalNamesInterface,
)

if TYPE_CHECKING:
    pass


class LocalNames(LocalNamesInterface):
    """The names and addresses this computer is reached by.

    Declared by `interfaces/server_interface.py::LocalNamesInterface`."""

    def names(self, bound: str) -> frozenset[str]:
        hostname = socket.gethostname().lower()
        names = {hostname, bound.lower()}
        names.add(hostname if hostname.endswith(".local") else f"{hostname}.local")
        try:
            infos = socket.getaddrinfo(hostname, None)
        except OSError:
            infos = []
        names.update(str(info[4][0]).lower() for info in infos)
        # A wildcard bind is not a name anyone can send in Host.
        return frozenset(names - {"0.0.0.0", "::"})  # nosec B104 - removed, not bound
