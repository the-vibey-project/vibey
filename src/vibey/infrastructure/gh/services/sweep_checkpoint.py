# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.services.interfaces.sweep_checkpoint_interface import (
    SweepCheckpointInterface,
)


class SweepCheckpoint(SweepCheckpointInterface):
    """Each completed step of one sweep, on disk the moment it finishes.

    A sweep is keyed by everything that makes two sweeps the same measurement -- the device
    fingerprint, the corpus hash and the replay method -- so a restart after a reboot takes
    the steps already measured for exactly this sweep, and a changed device, corpus or
    method starts clean rather than mixing readings that describe different things.
    """

    def __init__(self, directory: Path, identity: Mapping[str, Any]) -> None:
        canonical = json.dumps(dict(identity), sort_keys=True, separators=(",", ":"))
        self.key = hashlib.sha256(canonical.encode()).hexdigest()[:16]
        self.directory = directory / self.key
        self._identity = dict(identity)

    def _path(self, label: str) -> Path:
        return self.directory / f"step-{re.sub(r'[^A-Za-z0-9@_.-]', '_', label)}.json"

    def load(self, label: str) -> dict[str, Any] | None:
        try:
            data = json.loads(self._path(label).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict) or data.get("identity") != self._identity:
            return None
        return dict(data["step"])

    def save(self, label: str, step: Mapping[str, Any]) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        target = self._path(label)
        partial = target.with_suffix(".partial")
        document = {"identity": self._identity, "label": label, "step": dict(step)}
        partial.write_text(json.dumps(document, sort_keys=True) + "\n", encoding="utf-8")
        partial.replace(target)
