# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[ledger]`: whether a project's ledger is rotated, and which window is due (vibey#114).

Rotation is stage one of ADR-0123: a verified segment copy of an old window. No row is
removed. It is off until the project declares `standard_n`, the number of newest records
that stay outside any segment; no default is chosen for it (#114 leaves it open).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.ledger_window import LedgerWindow
from vibey.domain.engine.services.interfaces.ledger_rotation_policy_interface import (
    LedgerRotationPolicyInterface,
)


@dataclass(frozen=True, slots=True)
class LedgerRotationPolicy(LedgerRotationPolicyInterface):
    TABLE: ClassVar[str] = "ledger"
    CODEC: ClassVar[str] = "jsonl+zlib"
    DEFAULT_SEGMENT_RECORDS: ClassVar[int] = 1024
    # Rotating a window writes a few records of its own (its job's events and the seal), so
    # a window that small would feed itself.
    MIN_SEGMENT_RECORDS: ClassVar[int] = 64
    ARCHIVE_BUCKET: ClassVar[str] = "vibey-ledger"
    KEYS: ClassVar[tuple[str, ...]] = ("archive_bucket", "codec", "segment_records", "standard_n")

    standard_n: int | None = None
    segment_records: int = DEFAULT_SEGMENT_RECORDS
    codec: str = CODEC
    archive_bucket: str = ARCHIVE_BUCKET

    @classmethod
    def from_config(cls, config: Mapping[str, object]) -> LedgerRotationPolicy:
        """Read `[ledger]` from a configuration. Raises ConfigError for anything it
        cannot honour, an unknown key included."""
        table = config.get(cls.TABLE, {})
        if not isinstance(table, Mapping):
            raise ConfigError(cls.TABLE, "must be a table")
        for key in table:
            if key not in cls.KEYS:
                raise ConfigError(
                    f"{cls.TABLE}.{key}", f"unknown key; one of: {', '.join(cls.KEYS)}"
                )
        codec = table.get("codec", cls.CODEC)
        if codec != cls.CODEC:
            raise ConfigError(f"{cls.TABLE}.codec", f"must be {cls.CODEC!r}")
        bucket = table.get("archive_bucket", cls.ARCHIVE_BUCKET)
        if not isinstance(bucket, str) or not bucket.strip():
            raise ConfigError(f"{cls.TABLE}.archive_bucket", "must be a bucket name")
        size = table.get("segment_records", cls.DEFAULT_SEGMENT_RECORDS)
        standard_n = table.get("standard_n")
        return cls(
            standard_n=None if standard_n is None else cls._whole("standard_n", standard_n, 1),
            segment_records=cls._whole("segment_records", size, cls.MIN_SEGMENT_RECORDS),
            archive_bucket=bucket,
        )

    @classmethod
    def _whole(cls, key: str, value: object, minimum: int) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
            raise ConfigError(f"{cls.TABLE}.{key}", f"must be a whole number >= {minimum}")
        return value

    def next_window(self, *, latest_seq: int, sealed_through: int) -> LedgerWindow | None:
        """The window after the last sealed seq, once all of it is older than the newest
        `standard_n` records; None until then, and always when rotation is off."""
        if self.standard_n is None:
            return None
        last_seq = sealed_through + self.segment_records
        if last_seq > latest_seq - self.standard_n:
            return None
        return LedgerWindow(sealed_through + 1, last_seq)
