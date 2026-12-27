# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal
from typing import cast

from vibey.domain.engine.models.exported import Exported
from vibey.domain.engine.models.snapshot_unreadable import SnapshotUnreadable
from vibey.domain.engine.services.interfaces.snapshot_codec_interface import SnapshotCodecInterface
from vibey.domain.engine.services.snapshot import Snapshot
from vibey.domain.engine.services.state_sync_support import StateSyncSupport
from vibey.domain.engine.services.table_spec import TableSpec

type JsonValue = None | bool | int | Decimal | str | list[JsonValue] | dict[str, JsonValue]
type Row = Mapping[str, JsonValue]


class SnapshotCodec(SnapshotCodecInterface):
    """Builds snapshots from rows, and reads and writes their one canonical document."""

    def __init__(self, specs: Sequence[TableSpec] = StateSyncSupport.TABLES) -> None:
        self._specs = tuple(specs)

    @property
    def specs(self) -> tuple[TableSpec, ...]:
        return self._specs

    def key(self, spec: TableSpec, row: Row) -> str:
        missing = [column for column in spec.key if column not in row]
        if missing:
            raise SnapshotUnreadable(f"a {spec.name} row has no {', '.join(missing)}")
        return StateSyncSupport.canonical().dumps([row[column] for column in spec.key])

    def build(self, schema: Iterable[str], tables: Mapping[str, Iterable[Row]]) -> Snapshot:
        """A snapshot of these rows. A table this codec does not sync is refused."""
        known = {spec.name: spec for spec in self._specs}
        unknown = sorted(set(tables) - set(known))
        if unknown:
            raise SnapshotUnreadable(f"tables this vibey does not sync: {', '.join(unknown)}")
        built: dict[str, dict[str, Row]] = {}
        for name, rows in tables.items():
            keyed: dict[str, Row] = {}
            for row in rows:
                key = self.key(known[name], row)
                if key in keyed:
                    raise SnapshotUnreadable(f"two {name} rows share the key {key}")
                keyed[key] = row
            if keyed:
                built[name] = keyed
        return Snapshot(tuple(schema), built)

    def document(self, snapshot: Snapshot) -> dict[str, JsonValue]:
        tables: dict[str, JsonValue] = {}
        for spec in self._specs:
            rows = snapshot.rows(spec.name)
            if rows:
                tables[spec.name] = [dict(rows[key]) for key in sorted(rows)]
        return {
            "format": StateSyncSupport.FORMAT,
            "schema": list(snapshot.schema),
            "tables": tables,
        }

    def encode(self, snapshot: Snapshot) -> bytes:
        return StateSyncSupport.canonical().dumps(self.document(snapshot)).encode()

    def digest(self, snapshot: Snapshot) -> str:
        return hashlib.sha256(self.encode(snapshot)).hexdigest()

    def decode(self, data: bytes) -> Snapshot:
        try:
            document = StateSyncSupport.canonical().loads(data)
        except ValueError as bad:
            raise SnapshotUnreadable(f"the snapshot is not JSON: {bad}") from bad
        return self._from_document(document)

    def _from_document(self, document: JsonValue) -> Snapshot:
        if not isinstance(document, dict) or document.get("format") != StateSyncSupport.FORMAT:
            raise SnapshotUnreadable(f"not a {StateSyncSupport.FORMAT} snapshot")
        schema, tables = document.get("schema"), document.get("tables")
        if not isinstance(schema, list) or not all(isinstance(v, str) for v in schema):
            raise SnapshotUnreadable("the snapshot's schema is not a list of migrations")
        if not isinstance(tables, dict):
            raise SnapshotUnreadable("the snapshot's tables are not an object")
        rows: dict[str, list[Row]] = {}
        for name, listed in tables.items():
            if not isinstance(listed, list) or not all(isinstance(r, dict) for r in listed):
                raise SnapshotUnreadable(f"the snapshot's {name} rows are not objects")
            rows[name] = cast(list[Row], listed)
        return self.build([str(v) for v in schema], rows)

    def encode_export(self, exported: Exported) -> bytes:
        return (
            StateSyncSupport.canonical()
            .dumps(
                {
                    "format": StateSyncSupport.EXPORT_FORMAT,
                    "remote": exported.remote,
                    "base": exported.base,
                    "state": self.document(exported.snapshot),
                }
            )
            .encode()
        )

    def decode_export(self, data: bytes) -> Exported:
        try:
            document = StateSyncSupport.canonical().loads(data)
        except ValueError as bad:
            raise SnapshotUnreadable(f"the export is not JSON: {bad}") from bad
        if (
            not isinstance(document, dict)
            or document.get("format") != StateSyncSupport.EXPORT_FORMAT
        ):
            raise SnapshotUnreadable(f"not a {StateSyncSupport.EXPORT_FORMAT} file")
        remote, base = document.get("remote"), document.get("base")
        if not isinstance(remote, str) or not (base is None or isinstance(base, str)):
            raise SnapshotUnreadable("the export does not say which remote it came from")
        return Exported(self._from_document(document.get("state")), remote, base)
