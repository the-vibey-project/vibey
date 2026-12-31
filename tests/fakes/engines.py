# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory fakes for the engine seams: health, cursors, provider, preflight, feasibility."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from tests.fakes.projects import LedgerAppender
from vibey.application.engine.contracts.coordinate_reading import CoordinateReading
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.feasibility_assessment import FeasibilityAssessment
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.preflight_result import PreflightResult
from vibey.application.engine.contracts.rotation_cursor import RotationCursor
from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.services.circuit import Circuit
from vibey.domain.engine.services.engine import Engine
from vibey.infrastructure.engine.models.claude_loop_result import ClaudeLoopResult
from vibey.infrastructure.engine.models.model_turn_end import ModelTurnEnd
from vibey.infrastructure.engine.models.model_turn_start import ModelTurnStart
from vibey.infrastructure.engine.services.engine_health_changed_draft_builder import (
    EngineHealthChangedDraftBuilder,
)


class FakeEngineHealthRepository:
    """Implements `EngineHealthRepositoryInterface`, keyed by the stored engine id string."""

    def __init__(
        self,
        records: Iterable[EngineHealthRecord] = (),
        *,
        ledger: LedgerAppender | None = None,
        projects: ProjectStoreInterface | None = None,
        clock: ClockInterface | None = None,
    ) -> None:
        if ledger is not None and projects is None:
            raise ValueError("a ledgered health fake needs the projects its events are filed under")
        self._records = {(r.project_id, r.engine_id.value): r for r in records}
        self._ledger = ledger
        self._projects = projects
        self._clock = clock
        self._drafts = EngineHealthChangedDraftBuilder()

    async def get(self, project_id: UUID, engine_id: str) -> EngineHealthRecord | None:
        key = engine_id.value if isinstance(engine_id, EngineId) else engine_id
        return self._records.get((project_id, key))

    async def conformance_pass(self, engine_id: str, version: str) -> datetime | None:
        passes = [
            r.conformance_at
            for r in self._records.values()
            if r.engine_id.value == engine_id and r.version == version and r.conformance_ok
        ]
        return max((at for at in passes if at is not None), default=None)

    async def upsert(self, record: EngineHealthRecord) -> EngineHealthRecord:
        # Writers stay strict, as PostgreSQL's does: an unknown row is read (seed it
        # through the constructor) and never written.
        if Circuit.CIRCUIT_STATE_PARSER.known(str(record.circuit)) is None:
            raise ValueError(f"refusing to write unknown circuit {record.circuit!s}")
        if Engine.engine_id_parser().known(str(record.engine_id)) is None:
            raise ValueError(f"refusing to write health for unknown engine {record.engine_id}")
        key = (record.project_id, record.engine_id.value)
        await self._ledger_change(self._records.get(key), record)
        self._records[key] = record
        return record

    async def _ledger_change(
        self, before: EngineHealthRecord | None, after: EngineHealthRecord
    ) -> None:
        if self._ledger is None or self._projects is None:
            return
        if not self._drafts.changed(before, after):
            return
        project = await self._projects.get(after.project_id)
        if project is None:
            raise LookupError(f"no project {after.project_id} to file engine health under")
        await self._ledger.append(
            self._drafts.build(
                before=before,
                after=after,
                cycle=project.cycle,
                phase=project.phase,
                produced_at=self._clock.now() if self._clock else datetime.now(UTC),
            )
        )

    async def list_for_project(self, project_id: UUID) -> tuple[EngineHealthRecord, ...]:
        mine = (r for (pid, _), r in self._records.items() if pid == project_id)
        return tuple(sorted(mine, key=lambda r: r.engine_id.value))


class FakeRotationCursorRepository:
    """Implements `RotationCursorRepositoryInterface`."""

    def __init__(self) -> None:
        self._cursors: dict[tuple[UUID, str], RotationCursor] = {}

    async def get(self, project_id: UUID, engine_id: EngineId) -> RotationCursor | None:
        return self._cursors.get((project_id, engine_id.value))

    async def list_for_project(self, project_id: UUID) -> tuple[RotationCursor, ...]:
        mine = (c for (pid, _), c in self._cursors.items() if pid == project_id)
        return tuple(sorted(mine, key=lambda c: c.order))

    async def upsert(self, cursor: RotationCursor) -> RotationCursor:
        self._cursors[(cursor.project_id, cursor.engine_id.value)] = cursor
        return cursor

    async def update_many(
        self, project_id: UUID, cursors: tuple[RotationCursor, ...]
    ) -> tuple[RotationCursor, ...]:
        for cursor in cursors:
            await self.upsert(cursor)
        return cursors

    async def initialize_for_project(
        self, project_id: UUID, engines: tuple[EngineId, ...]
    ) -> tuple[RotationCursor, ...]:
        for order, engine_id in enumerate(engines):
            self._cursors.setdefault(
                (project_id, engine_id.value),
                RotationCursor(project_id=project_id, engine_id=engine_id, current=0, order=order),
            )
        return await self.list_for_project(project_id)


class StaticEngineProvider:
    """Implements `EngineProviderInterface` over a fixed pool of adapters."""

    def __init__(self, adapters: Mapping[EngineId, EngineAdapterInterface]) -> None:
        self._adapters = dict(adapters)
        self.selections: list[tuple[UUID, EngineId]] = []

    @property
    def pool(self) -> frozenset[EngineId]:
        return frozenset(self._adapters)

    async def select_for(self, job: JobRecord) -> EngineAdapterInterface:
        """The job's assigned engine if pooled, else the first pooled one by name."""
        if not self._adapters:
            raise LookupError("no engine in the pool")
        ordered = sorted(self._adapters, key=lambda e: e.value)
        chosen = next((e for e in ordered if e.value == job.assigned_engine), ordered[0])
        self.selections.append((job.id, chosen))
        return self._adapters[chosen]


class RecordingPreflightHealthService:
    """Implements `PreflightHealthServiceInterface`, keeping what it was told.

    Like the real service it never changes a conformance verdict, so seed `records`
    with the verdicts a test needs.
    """

    def __init__(
        self,
        records: Iterable[EngineHealthRecord] = (),
        now: datetime = datetime(2026, 1, 1, tzinfo=UTC),
    ) -> None:
        self._health = {(r.project_id, r.engine_id.value): r for r in records}
        self._now = now
        self.recorded: list[tuple[UUID, EngineId, PreflightResult]] = []

    async def record_preflight(
        self, project_id: UUID, engine_id: EngineId, preflight: PreflightResult
    ) -> EngineHealthRecord:
        self.recorded.append((project_id, engine_id, preflight))
        key = (project_id, engine_id.value)
        record = self._health.get(key) or self._new(project_id, engine_id)
        self._health[key] = replace(
            record,
            installed=preflight.installed,
            version=preflight.version,
            auth_ok_at=self._now if preflight.auth_ok else record.auth_ok_at,
        )
        return self._health[key]

    async def list_for_project(self, project_id: UUID) -> tuple[EngineHealthRecord, ...]:
        mine = (r for (pid, _), r in self._health.items() if pid == project_id)
        return tuple(sorted(mine, key=lambda r: r.engine_id.value))

    @staticmethod
    def _new(project_id: UUID, engine_id: EngineId) -> EngineHealthRecord:
        return EngineHealthRecord(
            project_id=project_id,
            engine_id=engine_id,
            installed=False,
            version=None,
            conformance_ok=False,
            conformance_at=None,
            auth_ok_at=None,
            circuit=CircuitState.CLOSED,
            capacity_state=None,
            resets_at=None,
            probe_next_at=None,
            probe_attempt=0,
            consecutive_fail=0,
            ewma_failure=0.0,
            cost_usd_cycle=0.0,
            selected_count=0,
        )


class ScriptedFeasibilityEvaluator:
    """Implements `RunFeasibilityEvaluatorInterface`, always answering `assessment`."""

    def __init__(self, assessment: FeasibilityAssessment) -> None:
        self._assessment = assessment
        self.calls: list[dict[str, object]] = []

    def evaluate(
        self,
        *,
        project_id: UUID,
        preflights: Mapping[EngineId, PreflightResult],
        health_records: Sequence[EngineHealthRecord],
        readings: Sequence[CoordinateReading] = (),
    ) -> FeasibilityAssessment:
        self.calls.append(
            {
                "project_id": project_id,
                "preflights": preflights,
                "health_records": health_records,
                "readings": readings,
            }
        )
        return self._assessment


class ScriptedFeasibilityProbe:
    """Implements `FeasibilityProbeInterface`, always reading `readings`."""

    def __init__(self, readings: Sequence[CoordinateReading] = ()) -> None:
        self.readings = tuple(readings)
        self.calls: list[UUID] = []

    async def read(self, project_id: UUID) -> tuple[CoordinateReading, ...]:
        self.calls.append(project_id)
        return self.readings


class RecordingModelTurns:
    """Implements `ModelTurnRecorderInterface`, keeping what it was told."""

    def __init__(self) -> None:
        self.starts: list[ModelTurnStart] = []
        self.ends: list[ModelTurnEnd] = []
        self._request_failure: BaseException | None = None
        self._completion_failure: BaseException | None = None

    def fail_next_request(self, exc: BaseException) -> None:
        self._request_failure = exc

    def fail_next_completion(self, exc: BaseException) -> None:
        self._completion_failure = exc

    async def requested(self, start: ModelTurnStart) -> None:
        failure, self._request_failure = self._request_failure, None
        if failure is not None:
            raise failure
        self.starts.append(start)

    async def completed(self, end: ModelTurnEnd) -> None:
        failure, self._completion_failure = self._completion_failure, None
        if failure is not None:
            raise failure
        self.ends.append(end)


class FixedEvidenceWeights:
    """Answers with the factors it was given, and records each question."""

    def __init__(self, factors: Mapping[EngineId, float] | None = None) -> None:
        self._factors = dict(factors or {})
        self.asked: list[tuple[UUID, tuple[EngineId, ...]]] = []

    async def factors(
        self, project_id: UUID, engines: Sequence[EngineId]
    ) -> Mapping[EngineId, float]:
        self.asked.append((project_id, tuple(engines)))
        return {engine: self._factors.get(engine, 1.0) for engine in engines}


class ScriptedBoundedLoop:
    """Implements `BoundedClaudeLoopInterface`: each response in turn, each call recorded."""

    def __init__(self, responses: Iterable[str]) -> None:
        self._responses = list(responses)
        self.calls: list[tuple[RunSpec, bool]] = []

    async def run(self, spec: RunSpec, *, web_search: bool = False) -> ClaudeLoopResult:
        self.calls.append((spec, web_search))
        name = f"run-{len(self.calls)}"
        return ClaudeLoopResult(
            name, spec.worktree_path / ".claudeloop/runs" / name, self._responses.pop(0)
        )

    def keep_reply(self, worktree: Path, result: ClaudeLoopResult) -> Path:
        path = result.run_dir / "unparsed-reply.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(result.response, encoding="utf-8")
        return path
