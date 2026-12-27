# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.services.interfaces.slot_evidence_store_interface import (
    SlotEvidenceStoreInterface,
)
from vibey.infrastructure.gh.services.slots import Slots


class SlotEvidenceStore(SlotEvidenceStoreInterface):
    """One JSON file per device fingerprint, and a request file beside it when a
    calibration has been asked for and not yet made."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    @staticmethod
    def resolve(declared: str = "", environ: Mapping[str, str] | None = None) -> Path:
        env = os.environ if environ is None else environ
        return Path(
            declared or env.get(Slots.SLOTS_DIR_ENV) or Slots.DEFAULT_SLOTS_DIR
        ).expanduser()

    def path(self, key: str) -> Path:
        return self.directory / f"{key}.json"

    def read(self, key: str) -> dict[str, Any] | None:
        try:
            data = json.loads(self.path(key).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def write(self, evidence: Mapping[str, Any]) -> Path:
        key = str(evidence["fingerprint_key"])
        self.directory.mkdir(parents=True, exist_ok=True)
        target = self.path(key)
        partial = target.with_suffix(".json.partial")
        partial.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        partial.replace(target)
        (self.directory / f"{key}.request.json").unlink(missing_ok=True)
        return target

    def request(self, key: str, reason: str) -> Path:
        target = self.directory / f"{key}.request.json"
        if not target.exists():
            self.directory.mkdir(parents=True, exist_ok=True)
            document = {"key": key, "reason": reason, "requested_at": datetime.now(UTC).isoformat()}
            target.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
        return target

    def requested(self, key: str) -> bool:
        return (self.directory / f"{key}.request.json").exists()
