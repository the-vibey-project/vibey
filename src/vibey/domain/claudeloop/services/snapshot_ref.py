# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Run handoff snapshot ADTs — pure, no I/O."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import ClassVar, Literal

from vibey.domain.claudeloop.services.interfaces.snapshot_ref_interface import SnapshotRefInterface


@dataclass(frozen=True, slots=True)
class SnapshotRef(SnapshotRefInterface):
    """Pointer to a written snapshot for callers / bus subscribers."""

    SNAPSHOT_SCHEMA_VERSION = 1

    SnapshotReason = Literal[
        "started",
        "stopped",
        "finished",
        "failed",
        "waiting",
        "status",
        "manual",
        "handoff",
    ]

    IMMUTABLE_REASONS: ClassVar[frozenset[SnapshotReason]] = frozenset(
        {"started", "stopped", "finished", "failed", "waiting", "manual", "handoff"}
    )

    BUNDLE_REASONS: ClassVar[frozenset[SnapshotReason]] = frozenset(
        {"stopped", "finished", "failed", "manual", "handoff"}
    )

    path: str
    digest: str
    reason: SnapshotReason
    immutable: bool
    bundle_path: str | None = None

    @staticmethod
    def canonical_json_bytes(payload: dict[str, object]) -> bytes:
        """Stable UTF-8 JSON for digests (sorted keys, no whitespace noise)."""
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode(
            "utf-8"
        )

    @staticmethod
    def digest_payload(payload: dict[str, object]) -> str:
        return hashlib.sha256(SnapshotRef.canonical_json_bytes(payload)).hexdigest()

    @staticmethod
    def parse_snapshot_reason(value: str) -> SnapshotRef.SnapshotReason:
        key = value.strip().lower()
        mapping: dict[str, SnapshotRef.SnapshotReason] = {
            "started": "started",
            "stopped": "stopped",
            "finished": "finished",
            "failed": "failed",
            "waiting": "waiting",
            "status": "status",
            "manual": "manual",
            "handoff": "handoff",
        }
        if key not in mapping:
            raise ValueError(
                f"invalid snapshot reason {value!r}; expected one of {sorted(mapping)}"
            )
        return mapping[key]
