# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Sequence
from importlib.metadata import Distribution
from pathlib import Path

from vibey.infrastructure.gh.services.interfaces.installed_distributions_interface import (
    InstalledDistributionsInterface,
)


class InstalledDistributions(InstalledDistributionsInterface):
    """Answers from `importlib.metadata`, looking where the interpreter imports from.

    `search_path` is the list of directories searched. It defaults to `sys.path`, which
    is the only answer that describes the process actually running; a test hands it a
    directory holding exactly the metadata it means to state.

    Deliberately NOT `importlib.metadata.packages_distributions()`. That walks every
    distribution on the path (about a tenth of a second in this workspace's virtualenv)
    and can name several providers of one top-level package without saying which one was
    imported. The question here is narrower and has an exact answer: does THIS
    distribution's RECORD list the file that is running?
    """

    IDENTITY_CHARS = 12

    def __init__(self, search_path: Sequence[str] | None = None) -> None:
        self._search_path = list(sys.path if search_path is None else search_path)

    def _find(self, distribution: str) -> Distribution | None:
        found = Distribution.discover(name=distribution, path=self._search_path)
        return next(iter(found), None)

    def version(self, distribution: str) -> str | None:
        found = self._find(distribution)
        if found is None:
            return None
        return found.version or None

    def installed_from_source(self, distribution: str) -> bool:
        found = self._find(distribution)
        if found is None:
            return False
        raw = found.read_text("direct_url.json")
        if raw is None:
            return False  # installed from an index: the way a published release arrives
        try:
            origin = json.loads(raw)
        except json.JSONDecodeError:
            return True
        return not isinstance(origin, dict) or "dir_info" in origin or "vcs_info" in origin

    def build_identity(self, distribution: str) -> str | None:
        found = self._find(distribution)
        if found is None or not self.installed_from_source(distribution):
            return None
        try:
            origin = json.loads(found.read_text("direct_url.json") or "")
            return str(origin["vcs_info"]["commit_id"])[: InstalledDistributions.IDENTITY_CHARS]
        except (json.JSONDecodeError, KeyError, TypeError):
            record = found.read_text("RECORD")
            if record is None:
                return None
            digest = hashlib.sha256(record.encode()).hexdigest()
            return digest[: InstalledDistributions.IDENTITY_CHARS]

    def installs(self, distribution: str, path: Path) -> bool:
        found = self._find(distribution)
        if found is None:
            return False
        target = path.resolve()
        return any(
            entry.parts[-2:] == target.parts[-2:]
            and Path(str(found.locate_file(entry))).resolve() == target
            for entry in found.files or ()
        )
