# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Append-only JSON lines of bench results (10.f: the evidence lives in the tree)."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from vibey.infrastructure.qwenloop.repositories.interfaces.evidence_log_interface import (
    EvidenceLogInterface,
)


class EvidenceLog(EvidenceLogInterface):
    def append(self, path: Path, record: Mapping[str, object]) -> None:
        """Add one line. Earlier lines are never rewritten, and a file that lost its final
        newline gets one first, so two records never share a line."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("ab+") as log:
            if log.seek(0, 2):
                log.seek(-1, 2)
                if log.read(1) != b"\n":
                    log.write(b"\n")
            log.write((json.dumps(record, sort_keys=True) + "\n").encode("utf-8"))
