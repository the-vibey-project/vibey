# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory fakes for the loop service's seams (ADR-0046)."""

from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from uuid import UUID

from vibey.domain.engine.models.loop_measurement import LoopMeasurement
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.models.seat_cursor import SeatCursor


class InMemoryRunResultStore:
    """RunResultStoreInterface in memory, keyed by (cwd, run_id). `fail_with` makes every
    write raise it, to prove a result is persisted before it is published and acked."""

    def __init__(self, *, fail_with: Exception | None = None) -> None:
        self.results: dict[tuple[str, UUID], RunResult] = {}
        self.writes: list[tuple[str, RunResult]] = []
        self.fail_with = fail_with

    def path(self, cwd: str, run_id: UUID) -> Path:
        return Path(cwd) / ".vibey" / "diagnostics" / f"{run_id}.result.json"

    def write(self, cwd: str, result: RunResult) -> None:
        if self.fail_with is not None:
            raise self.fail_with
        self.writes.append((cwd, result))
        self.results[(cwd, result.run_id)] = result

    def read(self, cwd: str, run_id: UUID) -> RunResult | None:
        return self.results.get((cwd, run_id))


class InMemoryLoopMeasurementLog:
    """LoopMeasurementLogInterface in memory: every measurement, in order."""

    def __init__(self, path: Path = Path("measurements.jsonl")) -> None:
        self._path = path
        self.records: list[LoopMeasurement] = []

    @property
    def path(self) -> Path:
        return self._path

    def record(self, measurement: LoopMeasurement) -> None:
        self.records.append(measurement)


class InMemoryRouteStore:
    """RouteStoreInterface in memory: the first route stored for an id wins."""

    def __init__(self) -> None:
        self.routes: dict[UUID, RunRouted] = {}
        self.created: list[UUID] = []

    def create_once(self, routed: RunRouted) -> RunRouted:
        if routed.route_id in self.routes:
            return self.routes[routed.route_id]
        self.routes[routed.route_id] = routed
        self.created.append(routed.route_id)
        return routed

    def get(self, route_id: UUID) -> RunRouted | None:
        return self.routes.get(route_id)

    def prune(self, older_than: datetime) -> int:
        old = [key for key, routed in self.routes.items() if routed.routed_at < older_than]
        for key in old:
            del self.routes[key]
        return len(old)


class InMemoryLoopCursorStore:
    """LoopCursorStoreInterface in memory; `saves` records every save, in order."""

    def __init__(self) -> None:
        self.cursors: dict[UUID | None, tuple[SeatCursor, ...]] = {}
        self.saves: list[tuple[UUID | None, tuple[SeatCursor, ...]]] = []

    def load(self, project_id: UUID | None) -> tuple[SeatCursor, ...]:
        return self.cursors.get(project_id, ())

    def save(self, project_id: UUID | None, cursors: Sequence[SeatCursor]) -> None:
        self.cursors[project_id] = tuple(cursors)
        self.saves.append((project_id, tuple(cursors)))
