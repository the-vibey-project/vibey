# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.services.interfaces.canary_ledger_interface import (
    CanaryLedgerInterface,
)
from vibey.infrastructure.gh.services.review_canary import ReviewCanary


class CanaryLedger(CanaryLedgerInterface):
    """Implements `CanaryLedgerInterface`: one JSON line per measurement, each carrying its
    sequence number, its predecessor's digest and its own.

    Not `vibey.infrastructure.gh.repositories.delivery_estimate_ledger.DeliveryEstimateLedger`, which the family would otherwise
    prefer: its `record` takes a delivery forecast and writes that ledger's own kind and
    format, so it cannot hold a measurement -- a capability gap. Its chain and its checks
    are the ones copied here, so a reader of either verifies the same way.

    `record_format` and `kind` name what a line holds. They default to the review canary's;
    another measurement that wants the same append-only chain (the autonomy scorecard,
    `scripts/autonomy_scorecard.py`) names its own rather than reimplementing the chain."""

    def __init__(
        self,
        *,
        record_format: str = ReviewCanary.LEDGER_FORMAT,
        kind: str = ReviewCanary.LEDGER_KIND,
    ) -> None:
        self._format = record_format
        self._kind = kind

    @staticmethod
    def digest(value: Mapping[str, Any]) -> str:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()

    def _records(self, path: Path) -> list[Mapping[str, Any]]:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return []
        records: list[Mapping[str, Any]] = []
        expected_previous, expected_seq = ReviewCanary._GENESIS, 1
        for number, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path} line {number} is not JSON: {exc.msg}") from exc
            if not isinstance(value, dict) or not isinstance(value.get("payload"), dict):
                raise TypeError(f"{path} line {number} is not a measurement record")
            if value.get("seq") != expected_seq:
                raise ValueError(
                    f"{path} line {number} has seq {value.get('seq')}, not {expected_seq}"
                )
            if value.get("previous_digest") != expected_previous:
                raise ValueError(f"{path} line {number} breaks the digest chain")
            digest = value.get("digest")
            if digest != self.digest({key: item for key, item in value.items() if key != "digest"}):
                raise ValueError(f"{path} line {number} has an invalid digest")
            records.append(value)
            expected_previous, expected_seq = str(digest), expected_seq + 1
        return records

    def read(self, path: Path) -> tuple[Mapping[str, Any], ...]:
        return tuple(record["payload"] for record in self._records(path))

    def append(self, path: Path, payload: Mapping[str, Any]) -> Mapping[str, Any]:
        records = self._records(path)
        previous = records[-1] if records else None
        envelope: dict[str, Any] = {
            "format": self._format,
            "kind": self._kind,
            "seq": len(records) + 1,
            "previous_digest": str(previous["digest"]) if previous else ReviewCanary._GENESIS,
            "payload": dict(payload),
        }
        envelope["digest"] = self.digest(envelope)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(envelope, sort_keys=True, separators=(",", ":")) + "\n")
        return envelope
