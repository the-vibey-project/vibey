# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.domain.engine.models.gate_run import GateRun


@dataclass(frozen=True, slots=True)
class ItemEvidence:
    """Every gate run for one work item's integration. No runs means unmeasured."""

    work_item_id: str
    runs: tuple[GateRun, ...]

    def __post_init__(self) -> None:
        if not self.work_item_id.strip():
            raise ValueError("item evidence names the work item it is for")

    @property
    def measured(self) -> bool:
        return bool(self.runs)

    def to_payload(self, *, cycle: int) -> dict[str, object]:
        """The `ArtifactProduced` payload a successful integrate records."""
        from vibey.domain.engine.services.integration_evidence import IntegrationEvidence

        return {
            "artifact_id": f"integrate-gates-{self.work_item_id}",
            "artifact_type": IntegrationEvidence.GATE_RESULTS_ARTIFACT_TYPE,
            "cycle": cycle,
            "work_item_id": self.work_item_id,
            "runs": [run.to_payload() for run in self.runs],
        }

    @classmethod
    def from_payload(cls, payload: Mapping[str, object]) -> "ItemEvidence | None":
        """The record read back, or None when it cannot be read. An unreadable record
        is no evidence -- it never becomes a pass."""
        work_item_id = payload.get("work_item_id")
        raw_runs = payload.get("runs")
        if not isinstance(work_item_id, str) or not isinstance(raw_runs, list):
            return None
        runs: list[GateRun] = []
        for raw in raw_runs:
            if not isinstance(raw, Mapping):
                return None
            command = raw.get("command")
            returncode = raw.get("returncode")
            output_tail = raw.get("output_tail", "")
            if (
                not isinstance(command, str)
                or not command.strip()
                or not isinstance(returncode, int)
                or isinstance(returncode, bool)
            ):
                return None
            runs.append(GateRun(command, returncode, str(output_tail)))
        try:
            return cls(work_item_id=work_item_id, runs=tuple(runs))
        except ValueError:
            return None
