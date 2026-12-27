# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where this machine's corpus index is: the declared file, else the person's state folder."""

from __future__ import annotations

from pathlib import Path

from vibey.infrastructure.engine.repositories.sqlite_corpus_index import SqliteCorpusIndex
from vibey.infrastructure.engine.services.interfaces.corpus_location_interface import (
    CorpusLocationInterface,
)
from vibey.infrastructure.engine.services.interfaces.disk_fit_check_interface import (
    DiskFitCheckInterface,
)
from vibey.infrastructure.engine.services.interfaces.user_state_folder_interface import (
    UserStateFolderInterface,
)
from vibey.infrastructure.engine.services.user_state_folder import UserStateFolder


class CorpusLocation(CorpusLocationInterface):
    def __init__(self, state: UserStateFolderInterface | None = None) -> None:
        self._state = state or UserStateFolder()

    def index(self, declared: str, disk: DiskFitCheckInterface | None = None) -> SqliteCorpusIndex:
        path = (
            Path(declared).expanduser()
            if declared
            else self._state.path() / "corpus" / "wikipedia.sqlite3"
        )
        return SqliteCorpusIndex(path, disk=disk)
