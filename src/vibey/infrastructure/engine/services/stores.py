# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re

from vibey.infrastructure.engine.services.interfaces.stores_interface import StoresInterface


class Stores(StoresInterface):
    """Where media evidence lives: records and cursors under the run folder, files under the
    visual context (plan section 14.5), written without ever following a link.

        .vibey/runs/<cycle>/visual/media/<asset-id>/<revision>.json     the asset record
        .vibey/runs/<cycle>/visual/media-cursors/<modality>.json        the per-modality cursor
        .vibey/context/visual/assets/<asset-id>/<revision>/<file>       the accepted bytes
    """

    _SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")

    _EXTENSION = re.compile(r"[a-z0-9]{1,8}")

    _REVISION_FILE = re.compile(r"[0-9]{1,9}\.json")

    @staticmethod
    def _name(value: str, what: str) -> str:
        if not Stores._SAFE_NAME.fullmatch(value) or ".." in value:
            raise ValueError(f"{what} {value!r} is not a safe file name")
        return value
