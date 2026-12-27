# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from collections.abc import Sequence
from uuid import UUID

from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.cli.engine.services.interfaces.engines_presenter_interface import (
    EnginesPresenterInterface,
)


class EnginesPresenter(EnginesPresenterInterface):
    """Renders engine health rows."""

    def document(self, record: EngineHealthRecord) -> dict[str, object]:
        return {
            "engine_id": record.engine_id.value,
            "installed": record.installed,
            "version": record.version,
            "conformance_ok": record.conformance_ok,
            "circuit": self.circuit(record),
            "capacity_state": str(record.capacity_state) if record.capacity_state else None,
            "consecutive_fail": record.consecutive_fail,
            "cost_usd_cycle": record.cost_usd_cycle,
            "selected_count": record.selected_count,
        }

    @staticmethod
    def circuit(record: EngineHealthRecord) -> str:
        return record.circuit.value if hasattr(record.circuit, "value") else str(record.circuit)

    def table(self, records: Sequence[EngineHealthRecord]) -> list[str]:
        lines = [
            f"{'ENGINE':<12} {'VERSION':<10} {'CIRCUIT':<10} "
            f"{'FAILS':<6} {'SELECTED':<10} {'COST':<8}",
            "-" * 60,
        ]
        lines += [
            f"{r.engine_id:<12} {r.version or '-':<10} {self.circuit(r):<10} "
            f"{r.consecutive_fail:<6} {r.selected_count:<10} ${r.cost_usd_cycle:<7.2f}"
            for r in records
        ]
        return lines

    def engines_json(self, project_id: UUID, records: Sequence[EngineHealthRecord]) -> str:
        document = {
            "project_id": str(project_id),
            "engines": [self.document(record) for record in records],
        }
        return json.dumps(document, indent=2)
