# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from vibey.infrastructure.gh.services.interfaces.run_record_interface import RunRecordInterface


@dataclass(frozen=True)
class RunRecord(RunRecordInterface):
    """One run, and the record that answered for it (`RunRecordInterface`, by shape)."""

    run_id: int
    created_at: str
    conclusion: str
    source: str
    record: Mapping[str, Any] | None = None
    problem: str = ""

    def as_json(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "created_at": self.created_at,
            "conclusion": self.conclusion,
            "source": self.source,
            "record": dict(self.record) if self.record is not None else None,
            "problem": self.problem,
        }
