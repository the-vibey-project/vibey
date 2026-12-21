# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from pathlib import Path

from vibey.application.engine.models.invalid_ledger_shard import InvalidLedgerShard
from vibey.application.engine.models.ledger_shard import LedgerShard
from vibey.application.engine.models.shard_header import ShardHeader
from vibey.domain.engine.models.invalid_ledger_record import InvalidLedgerRecord
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.infrastructure.engine.repositories.interfaces.jsonl_shard_store_interface import (
    JsonlShardStoreInterface,
)
from vibey.infrastructure.engine.services.interfaces.ledger_lines_interface import (
    LedgerLinesInterface,
)
from vibey.infrastructure.engine.services.interfaces.shard_header_codec_interface import (
    ShardHeaderCodecInterface,
)
from vibey.infrastructure.engine.services.ledger_lines import LedgerLines
from vibey.infrastructure.engine.services.static_export import StaticExport


class JsonlShardStore(JsonlShardStoreInterface):
    """Writes and reads a shard as JSON Lines: the header line, then one record per line."""

    def __init__(
        self,
        *,
        headers: ShardHeaderCodecInterface | None = None,
        lines: LedgerLinesInterface = LedgerLines.ledger_lines(),
        header_key: str = StaticExport.DEFAULT_HEADER_KEY,
    ) -> None:
        if headers is None:
            headers = StaticExport.shard_headers()
        self._headers = headers
        self._lines = lines
        self._header_key = header_key

    def write(self, shard: LedgerShard, path: Path) -> None:
        header = json.dumps(
            {self._header_key: self._headers.to_document(shard.header)},
            sort_keys=True,
            separators=(",", ":"),
        )
        body = [header, *(self._lines.encode(record) for record in shard.records)]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(body) + "\n", encoding="utf-8")

    def read(self, path: Path) -> LedgerShard:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise InvalidLedgerShard(f"cannot read {path}: {exc}") from exc
        numbered = [(number, line) for number, line in enumerate(text.splitlines(), 1) if line]
        if not numbered:
            raise InvalidLedgerShard("the file is empty; a shard starts with its header line")
        (first_number, first_line), *rest = numbered
        return LedgerShard(
            header=self._header(first_number, first_line),
            records=tuple(self._record(number, line) for number, line in rest),
        )

    def _header(self, number: int, line: str) -> ShardHeader:
        try:
            document = json.loads(line)
        except json.JSONDecodeError as exc:
            raise InvalidLedgerShard(f"line {number}: not JSON: {exc.msg}") from exc
        if not isinstance(document, dict) or set(document) != {self._header_key}:
            raise InvalidLedgerShard(
                f"line {number}: a shard starts with its header, "
                f'{{"{self._header_key}": {{...}}}}, and nothing else on that line'
            )
        return self._headers.from_document(document[self._header_key])

    def _record(self, number: int, line: str) -> LedgerEvent:
        try:
            return self._lines.decode(line)
        except InvalidLedgerRecord as exc:
            raise InvalidLedgerShard(f"line {number}: {exc}") from exc
