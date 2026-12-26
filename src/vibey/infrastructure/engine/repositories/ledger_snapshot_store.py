# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import json
from collections.abc import Callable, Coroutine, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from vibey.application.engine.contracts.forge_record_row import ForgeRecordRow
from vibey.application.engine.services.interfaces.forge_record_sink_interface import (
    ForgeRecordSinkInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.ledger_snapshot_store_interface import (
    LedgerSnapshotStoreInterface,
)
from vibey.infrastructure.engine.services.credential_redactor import CredentialRedactor
from vibey.infrastructure.engine.services.interfaces.credential_redactor_interface import (
    CredentialRedactorInterface,
)
from vibey.infrastructure.gh.models._chain import _Chain
from vibey.infrastructure.gh.models.append_outcome import AppendOutcome
from vibey.infrastructure.gh.models.chain_head import ChainHead
from vibey.infrastructure.gh.models.forge_snapshot_interface_support import Observation
from vibey.infrastructure.gh.models.snapshot_store_error import SnapshotStoreError
from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
from vibey.infrastructure.gh.services.record_checker import RecordChecker
from vibey.infrastructure.gh.services.record_sealer import RecordSealer


class LedgerSnapshotStore(LedgerSnapshotStoreInterface):
    """The second store vibey-gh's snapshot seam was left open for (ADR-0112).

    The snapshot store port is synchronous, as vibey-gh is, and the sink is not. `run`
    says how one call to the sink is carried out (`asyncio.Runner().run`, or a hand-off to
    a running loop), so this class never starts or borrows a loop of its own.

    A credential is redacted before its record is sealed, so what the ledger seals is what
    it holds.
    """

    def __init__(
        self,
        sink: ForgeRecordSinkInterface,
        *,
        forge: str,
        repository: str,
        run: Callable[[Coroutine[Any, Any, Any]], Any],
        redactor: CredentialRedactorInterface | None = None,
    ) -> None:
        self._sink = sink
        self._forge = forge
        self._repository = repository
        self._run = run
        self._redactor = CredentialRedactor() if redactor is None else redactor
        self._chains: dict[str, _Chain] = {}
        self._records: dict[str, list[dict[str, Any]]] = {}

    def manifest(self) -> Mapping[str, Any] | None:
        text = self._run(self._sink.latest_manifest(self._forge, self._repository))
        if text is None:
            return None
        value = json.loads(text)
        if not isinstance(value, dict) or value.get("schema") != ForgeSnapshot.MANIFEST_SCHEMA:
            raise SnapshotStoreError(
                f"the latest forge_capture is not a {ForgeSnapshot.MANIFEST_SCHEMA} manifest"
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
        sealer = RecordSealer(self._forge, self._repository)
        head, count = loaded.head, loaded.records
        latest = dict(loaded.latest)
        records: list[dict[str, Any]] = []
        rows: list[ForgeRecordRow] = []
        unchanged = 0
        for native_id, observed in observations:
            payload = self._redactor.redact_payload(observed)
            content = ForgeSnapshot.digest(payload)
            if latest.get((native_class, native_id)) == content:
                unchanged += 1
                continue
            record = sealer.seal(forge_class, native_class, native_id, captured_at, payload, head)
            count += 1
            head = record["sha256"]
            latest[(native_class, native_id)] = content
            records.append(record)
            rows.append(
                ForgeRecordRow(
                    forge=self._forge,
                    repository=self._repository,
                    forge_class=forge_class,
                    position=count,
                    native_class=native_class,
                    native_id=native_id,
                    captured_at=ForgeSnapshot.moment(captured_at),
                    payload_sha256=content,
                    prev=record["prev"],
                    sha256=record["sha256"],
                    record=ForgeSnapshot.canonical_bytes(record).decode(),
                )
            )
        if rows:
            # Remembered only once the ledger holds it, so a failed write is retried whole.
            self._run(self._sink.append(rows))
            loaded.records, loaded.head, loaded.latest = count, head, latest
            self._records[forge_class].extend(records)
        return AppendOutcome(len(rows), unchanged, loaded.records, loaded.head)

    def write_manifest(self, manifest: Mapping[str, Any]) -> Path:
        """Keep the manifest; the path returned names its row, not a file."""
        position = self._run(
            self._sink.append_manifest(
                self._forge,
                self._repository,
                str(manifest["captured_at"]),
                json.dumps(manifest, sort_keys=True),
            )
        )
        return Path("forge_capture") / str(position)

    def records(self, forge_class: str) -> Iterator[Mapping[str, Any]]:
        self._load(forge_class)
        yield from self._records[forge_class]

    def _load(self, forge_class: str) -> _Chain:
        if forge_class in self._chains:
            return self._chains[forge_class]
        loaded = _Chain()
        records: list[dict[str, Any]] = []
        checker = RecordChecker(self._forge, self._repository, forge_class)
        lines = self._run(self._sink.chain(self._forge, self._repository, forge_class))
        for position, line in enumerate(lines, start=1):
            record, fault = checker.check(line.encode(), loaded.head)
            if record is None:
                raise SnapshotStoreError(f"forge_record {forge_class} position {position} {fault}")
            records.append(record)
            loaded.records = position
            loaded.head = record["sha256"]
            loaded.latest[(record["native_class"], record["native_id"])] = record["payload_sha256"]
        self._chains[forge_class] = loaded
        self._records[forge_class] = records
        return loaded
