# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.models._chain import _Chain
from vibey.infrastructure.gh.models.append_outcome import AppendOutcome
from vibey.infrastructure.gh.models.chain_head import ChainHead
from vibey.infrastructure.gh.models.forge_snapshot_interface_support import (
    Observation,
)
from vibey.infrastructure.gh.models.snapshot_store_error import SnapshotStoreError
from vibey.infrastructure.gh.repositories.interfaces.jsonl_snapshot_store_interface import (
    JsonlSnapshotStoreInterface,
)
from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
from vibey.infrastructure.gh.services.interfaces.snapshot_store_interface import (
    SnapshotStoreInterface,
)
from vibey.infrastructure.gh.services.record_checker import RecordChecker


class JsonlSnapshotStore(JsonlSnapshotStoreInterface, SnapshotStoreInterface):
    def __init__(self, root: Path, *, forge: str, repository: str) -> None:
        self._root = root
        self._forge = forge
        self._repository = repository
        self._chains: dict[str, _Chain] = {}

    def path(self, forge_class: str) -> Path:
        return self._root / f"{forge_class}.jsonl"

    def manifest(self) -> Mapping[str, Any] | None:
        path = self._root / ForgeSnapshot.MANIFEST_NAME
        if not path.is_file():
            return None
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as error:
            raise SnapshotStoreError(f"{path} is not JSON: {error}") from error
        if not isinstance(value, dict) or value.get("schema") != ForgeSnapshot.MANIFEST_SCHEMA:
            raise SnapshotStoreError(f"{path} is not a {ForgeSnapshot.MANIFEST_SCHEMA} manifest")
        if (value.get("forge"), value.get("repository")) != (self._forge, self._repository):
            raise SnapshotStoreError(
                f"{path} describes {value.get('forge')} {value.get('repository')}, not {self._forge} {self._repository}"
            )
        return value

    def chain(self, forge_class: str) -> ChainHead:
        loaded = self._load(forge_class)
        return ChainHead(loaded.records, loaded.head)

    def append(
        self,
        forge_class: str,
        native_class: str,
        captured_at: str,
        observations: Sequence[Observation],
    ) -> AppendOutcome:
        loaded = self._load(forge_class)
        lines: list[str] = []
        unchanged = 0
        for native_id, payload in observations:
            content = ForgeSnapshot.digest(payload)
            key = (native_class, native_id)
            if loaded.latest.get(key) == content:
                unchanged += 1
                continue
            record: dict[str, Any] = {
                "schema": ForgeSnapshot.RECORD_SCHEMA,
                "forge": self._forge,
                "repository": self._repository,
                "class": forge_class,
                "native_class": native_class,
                "native_id": native_id,
                "captured_at": captured_at,
                "payload": payload,
                "payload_sha256": content,
                "prev": loaded.head,
            }
            record["sha256"] = ForgeSnapshot.digest(record)
            lines.append(ForgeSnapshot.canonical_bytes(record).decode() + "\n")
            loaded.records += 1
            loaded.head = record["sha256"]
            loaded.latest[key] = content
        if lines:
            self._root.mkdir(parents=True, exist_ok=True)
            with self.path(forge_class).open("a", encoding="utf-8") as handle:
                handle.write("".join(lines))
        return AppendOutcome(len(lines), unchanged, loaded.records, loaded.head)

    def write_manifest(self, manifest: Mapping[str, Any]) -> Path:
        self._root.mkdir(parents=True, exist_ok=True)
        path = self._root / ForgeSnapshot.MANIFEST_NAME
        partial_path = path.with_name(f"{ForgeSnapshot.MANIFEST_NAME}.partial")
        partial_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        os.replace(partial_path, path)
        return path

    def records(self, forge_class: str) -> Iterator[Mapping[str, Any]]:
        path = self.path(forge_class)
        if not path.is_file():
            return
        previous: str | None = None
        with path.open("rb") as handle:
            for number, line in enumerate(handle, start=1):
                record = self._parse(path, number, line, forge_class, previous)
                previous = record["sha256"]
                yield record

    def _load(self, forge_class: str) -> _Chain:
        if forge_class in self._chains:
            return self._chains[forge_class]
        loaded = _Chain()
        path = self.path(forge_class)
        if path.is_file():
            previous: str | None = None
            with path.open("rb") as handle:
                for number, line in enumerate(handle, start=1):
                    record = self._parse(path, number, line, forge_class, previous)
                    loaded.records += 1
                    loaded.head = record["sha256"]
                    previous = loaded.head
                    loaded.latest[(record["native_class"], record["native_id"])] = record[
                        "payload_sha256"
                    ]
        self._chains[forge_class] = loaded
        return loaded

    def _parse(
        self,
        path: Path,
        number: int,
        line: bytes,
        forge_class: str,
        previous: str | None,
    ) -> dict[str, Any]:
        checker = RecordChecker(self._forge, self._repository, forge_class)
        record, fault = checker.check(line, previous)
        if record is None:
            raise SnapshotStoreError(f"{path} line {number} {fault}")
        return record
