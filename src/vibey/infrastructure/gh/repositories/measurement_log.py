# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import fcntl
import hashlib
import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Final

from vibey.infrastructure.gh.repositories.interfaces.measurement_log_interface import (
    MeasurementLogInterface,
)


class MeasurementLog(MeasurementLogInterface):
    """An append-only, digest-chained JSONL file of measurements (8.g).

    Each line's payload is vibey's family-neutral `vibey.measurement/1` format
    (`MeasurementCodec`), held here as plain JSON so that the forge tooling, which
    may run where no database exists, needs nothing from the engine to write it.

    A torn last line (a writer killed mid-write) is refused by both `read` and
    `append`: the log is never silently repaired.
    """

    MEASUREMENT_LOG_FORMAT: Final = "vibey-measurement-log/v1"
    MEASUREMENT_SCHEMA: Final = "vibey.measurement/1"
    DEFAULT_MEASUREMENT_LOG: Final = Path(".vibey/measurements.jsonl")
    _GENESIS: Final = "0" * 64

    def append(self, payload: Mapping[str, object], path: Path) -> int:
        """Add one measurement and return its seq; a known `measurement_id` adds nothing."""
        measurement_id = payload.get("measurement_id")
        if payload.get("schema") != self.MEASUREMENT_SCHEMA or not (
            isinstance(measurement_id, str) and measurement_id
        ):
            raise ValueError(
                "a measurement log takes vibey.measurement/1 payloads with a measurement_id"
            )
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a+", encoding="utf-8") as handle:
            # Held for the whole append, so two writers never claim one seq.
            fcntl.flock(handle, fcntl.LOCK_EX)
            handle.seek(0)
            records = self._parse(handle.read())
            for record in records:
                if record["measurement_id"] == measurement_id:
                    return int(str(record["seq"]))
            envelope: dict[str, object] = {
                "format": self.MEASUREMENT_LOG_FORMAT,
                "seq": len(records) + 1,
                "measurement_id": measurement_id,
                "produced_at": payload.get("ended_at"),
                "previous_digest": records[-1]["digest"] if records else self._GENESIS,
                "payload": dict(payload),
            }
            envelope["digest"] = self._digest(envelope)
            handle.write(json.dumps(envelope, sort_keys=True, separators=(",", ":")) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        return len(records) + 1

    def read(self, path: Path) -> tuple[Mapping[str, object], ...]:
        """Every record in order, the chain verified; a missing file is empty."""
        try:
            with path.open(encoding="utf-8") as handle:
                fcntl.flock(handle, fcntl.LOCK_SH)
                text = handle.read()
        except FileNotFoundError:
            return ()
        return self._parse(text)

    def _parse(self, text: str) -> tuple[Mapping[str, object], ...]:
        records: list[Mapping[str, object]] = []
        previous = self._GENESIS
        for number, line in enumerate(text.split("\n"), start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise self._broken(number, "is not JSON") from error
            if not isinstance(record, dict):
                raise self._broken(number, "is not an object")
            if record.get("format") != self.MEASUREMENT_LOG_FORMAT:
                raise self._broken(number, f"has format {record.get('format')!r}")
            seq, expected = record.get("seq"), len(records) + 1
            if type(seq) is not int or seq != expected:
                raise self._broken(number, f"has seq {seq!r}, expected {expected}")
            if record.get("previous_digest") != previous:
                raise self._broken(number, "breaks the digest chain")
            digest = record.get("digest")
            if digest != self._digest({k: v for k, v in record.items() if k != "digest"}):
                raise self._broken(number, "has an invalid digest")
            if not isinstance(record.get("payload"), dict):
                raise self._broken(number, "has no object payload")
            if not isinstance(record.get("measurement_id"), str):
                raise self._broken(number, "has no measurement_id")
            previous = str(digest)
            records.append(record)
        return tuple(records)

    @staticmethod
    def _broken(number: int, reason: str) -> ValueError:
        return ValueError(f"measurement log line {number}: {reason}")

    @staticmethod
    def _digest(value: Mapping[str, object]) -> str:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()
