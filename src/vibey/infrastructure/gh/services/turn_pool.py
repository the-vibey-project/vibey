# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from vibey.infrastructure.gh.services.interfaces.turn_pool_interface import TurnPoolInterface
from vibey.infrastructure.gh.services.pool_run import PoolRun
from vibey.infrastructure.gh.services.slots import Slots


class TurnPool(TurnPoolInterface):
    """Reads a turn pool: JSON lines, one `PoolRun` each (schema `vibey-gh/turn-pool/1`)."""

    @staticmethod
    def load(path: Path) -> tuple[list[PoolRun], str]:
        raw = path.read_bytes()
        runs = []
        for number, line in enumerate(raw.decode("utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            data = json.loads(line)
            if data.get("schema") != Slots.POOL_SCHEMA:
                raise ValueError(f"{path}:{number} is not a {Slots.POOL_SCHEMA} line")
            runs.append(
                PoolRun(
                    run=str(data["run"]),
                    source=str(data.get("source", "")),
                    tools=list(data.get("tools", [])),
                    preamble=list(data["preamble"]),
                    turns=list(data["turns"]),
                    notes=tuple(str(note) for note in data.get("notes", [])),
                )
            )
        return runs, hashlib.sha256(raw).hexdigest()
