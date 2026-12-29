# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import re
import tomllib
from pathlib import PurePosixPath
from typing import Any

from vibey.infrastructure.gh.services.interfaces.package_manifests_interface import (
    PackageManifestsInterface,
)


class PackageManifests(PackageManifestsInterface):
    """Reads and writes the version in npm's and Cargo's manifests and lockfiles (ADR-0142).

    A lockfile is edited rather than regenerated: npm and cargo would need their toolchains
    and a network on the release machine, and could move a dependency while they were there.
    """

    NAMES = ("Cargo.toml", "Cargo.lock", "package.json", "package-lock.json")
    _VERSION_LINE = re.compile(r'^(version\s*=\s*")[^"]+(")', re.MULTILINE)
    _JSON_VERSION = re.compile(r'("version"\s*:\s*")[^"]*(")')
    _PEP440_DEV = re.compile(r"\.dev(\d+)$")

    def owns(self, rel: str) -> bool:
        return PurePosixPath(rel).name in self.NAMES

    def read(self, rel: str, text: str) -> str | None:
        name = PurePosixPath(rel).name
        try:
            if name == "Cargo.toml":
                version = tomllib.loads(text).get("package", {}).get("version")
            elif name == "Cargo.lock":
                local = [p for p in tomllib.loads(text).get("package", []) if "source" not in p]
                version = local[0].get("version") if local else None
            else:
                version = json.loads(text).get("version")
        except ValueError:
            return None
        return version if isinstance(version, str) else None

    def write(self, rel: str, text: str, version: str) -> str:
        name = PurePosixPath(rel).name
        # npm and Cargo take semver, which spells 1.2.0.dev5 as 1.2.0-dev.5.
        version = self._PEP440_DEV.sub(r"-dev.\1", version)
        if name == "Cargo.toml":
            return self._cargo(rel, text, version, "[package]")
        if name == "Cargo.lock":
            return self._cargo(rel, text, version, "[[package]]")
        # npm states the version first in the file, and its lockfile again for the root package.
        count = 2 if name == "package-lock.json" else 1
        written = self._JSON_VERSION.sub(rf"\g<1>{version}\g<2>", text, count)
        if self._stated(name, written) != [version] * count:
            raise RuntimeError(f"{rel}: expected its own version first, found it elsewhere")
        return written

    @staticmethod
    def _stated(name: str, text: str) -> list[Any]:
        data = json.loads(text)
        lock = name == "package-lock.json"
        return [data.get("version"), *([data["packages"][""].get("version")] if lock else [])]

    def _cargo(self, rel: str, text: str, version: str, header: str) -> str:
        """Every table under `header` that is this repository's own: it names no source."""
        tables = re.split(r"^(?=\[)", text, flags=re.MULTILINE)
        written = 0
        for index, table in enumerate(tables):
            if table.startswith(header) and not re.search(r"^source\s*=", table, re.MULTILINE):
                tables[index], count = self._VERSION_LINE.subn(rf"\g<1>{version}\g<2>", table, 1)
                written += count
        if not written:
            raise RuntimeError(f"{rel}: expected a {header} version, found none")
        return "".join(tables)
