# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SnapshotRef` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SnapshotRefInterface(Protocol):
    @staticmethod
    def canonical_json_bytes(payload: dict[str, object]) -> bytes:
        """Stable UTF-8 JSON for digests (sorted keys, no whitespace noise)."""
        ...

    @staticmethod
    def digest_payload(payload: dict[str, object]) -> str: ...

    @staticmethod
    def parse_snapshot_reason(value: str) -> Any: ...
