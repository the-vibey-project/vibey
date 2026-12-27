# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
import tomllib
from collections.abc import Mapping
from pathlib import Path

from vibey.infrastructure.gh.services.interfaces.lockfile_versions_interface import (
    LockfileVersionsInterface,
)


class LockfileVersions(LockfileVersionsInterface):
    """Reads the `[[package]]` tables of a TOML lockfile such as `uv.lock` (#134).

    A lock may resolve one distribution to several versions, one per environment marker.
    All of them are kept: the lock does not say here which one this environment takes, so
    any of them counts as installed at a locked version.
    """

    def read(self, lock: Path) -> Mapping[str, frozenset[str]]:
        table = tomllib.loads(lock.read_text(encoding="utf-8"))
        packages = table.get("package")
        if not isinstance(packages, list):
            raise ValueError(f"{lock.name} has no [[package]] tables")
        versions: dict[str, set[str]] = {}
        for package in packages:
            if not isinstance(package, dict):
                raise ValueError(f"{lock.name} has a package entry that is not a table")
            name, version = package.get("name"), package.get("version")
            if isinstance(name, str) and isinstance(version, str):
                versions.setdefault(self.normalise(name), set()).add(version)
        return {name: frozenset(found) for name, found in versions.items()}

    def normalise(self, distribution: str) -> str:
        return re.sub(r"[-_.]+", "-", distribution).lower()
