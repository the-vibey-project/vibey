# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.models.break_model import BreakModel
from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
from vibey.infrastructure.gh.services.interfaces.snapshot_verifier_interface import (
    SnapshotVerifierInterface,
)
from vibey.infrastructure.gh.services.record_checker import RecordChecker


class SnapshotVerifier(SnapshotVerifierInterface):
    """Re-derives every seal in a snapshot directory from its own bytes (#1570).

    Needs no forge, no network and no credentials: the manifest names the forge and the
    repository, each class file is walked with the same `RecordChecker` the store uses, and
    each file's record count and head are compared to what the manifest says it wrote.
    """

    def __init__(self, root: Path) -> None:
        self._root = root

    def verify(self) -> tuple[BreakModel, ...]:
        manifest = self._manifest()
        if isinstance(manifest, BreakModel):
            return (manifest,)
        found: list[BreakModel] = []
        declared = manifest.get("classes")
        entries: Mapping[str, Any] = declared if isinstance(declared, dict) else {}
        names = [spec.name for spec in ForgeSnapshot.classes()]
        for path in sorted(self._root.glob("*.jsonl")):
            if path.stem not in entries:
                found.append(
                    BreakModel(
                        path.stem,
                        None,
                        "unlisted-file",
                        f"{path.name} is not named by the manifest",
                    )
                )
        for name in names:
            entry = entries.get(name)
            found.extend(self._class(manifest, name, entry if isinstance(entry, dict) else None))
        return tuple(found)

    def _manifest(self) -> Mapping[str, Any] | BreakModel:
        path = self._root / ForgeSnapshot.MANIFEST_NAME
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError) as error:
            return BreakModel(
                "manifest", None, "manifest-unreadable", f"{path} cannot be read: {error}"
            )
        if (
            not isinstance(value, dict)
            or value.get("schema") != ForgeSnapshot.MANIFEST_SCHEMA
            or not isinstance(value.get("forge"), str)
            or not isinstance(value.get("repository"), str)
        ):
            return BreakModel(
                "manifest",
                None,
                "manifest-unreadable",
                f"{path} is not a {ForgeSnapshot.MANIFEST_SCHEMA} manifest",
            )
        return value

    def _class(
        self, manifest: Mapping[str, Any], name: str, entry: Mapping[str, Any] | None
    ) -> list[BreakModel]:
        path = self._root / f"{name}.jsonl"
        recorded = entry.get("records") if entry is not None else 0
        wanted = recorded if isinstance(recorded, int) else 0
        if not path.is_file():
            if wanted > 0:
                return [
                    BreakModel(
                        name,
                        None,
                        "missing-file",
                        f"{path.name} is missing; the manifest records {wanted}",
                    )
                ]
            return []
        checker = RecordChecker(str(manifest["forge"]), str(manifest["repository"]), name)
        previous: str | None = None
        records = 0
        with path.open("rb") as handle:
            for number, line in enumerate(handle, start=1):
                kind = checker.kind(line, previous)
                if kind is not None:
                    _, fault = checker.check(line, previous)
                    return [BreakModel(name, number, kind, f"{path.name} line {number} {fault}")]
                previous = json.loads(line)["sha256"]
                records += 1
        if entry is None:  # already reported as unlisted
            return []
        if records > wanted:
            return [
                BreakModel(
                    name,
                    None,
                    "manifest-behind",
                    f"{path.name} holds {records} records but the manifest records {wanted}",
                )
            ]
        if records < wanted or previous != entry.get("head"):
            return [
                BreakModel(
                    name,
                    None,
                    "head-mismatch",
                    f"{path.name} ends at record {records} with head {previous}; "
                    f"the manifest records {wanted} ending at {entry.get('head')}",
                )
            ]
        return []
