# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The claim-time look at an active engine failover: probe, then hand back (ADR-0070)."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from vibey.application.engine.contracts.engine_failover_decision import EngineFailoverDecision
from vibey.application.engine.contracts.engine_probe_outcome import EngineProbeOutcome
from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.process_result import ProcessResult
from vibey.application.engine.services.engine_failover_prober import EngineFailoverProber
from vibey.application.engine.services.failover_handoff_gate import FailoverHandoffGate
from vibey.application.engine.services.interfaces.engine_failover_prober_interface import (
    EngineFailoverProberInterface,
)
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.failover_kind import FailoverKind
from vibey.domain.engine.models.failover_record import FailoverRecord
from vibey.domain.engine.models.failover_settings import FailoverSettings
from vibey.domain.engine.models.gate_mode import GateMode
from vibey.domain.engine.models.gate_result import GateResult
from vibey.domain.engine.services.failover_status import FailoverStatus

NOW = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)
PROJECT = uuid4()
SETTINGS = FailoverSettings(probe_interval=timedelta(minutes=30))
OK_STDOUT = '{"is_error": false, "subtype": "success"}'
OK_RESULT = ProcessResult(0, OK_STDOUT)


class Clock:
    def __init__(self) -> None:
        self.at = NOW

    def now(self) -> datetime:
        return self.at


class EmptyLedger:
    async def all_for_project(self, project_id: UUID) -> tuple[()]:
        return ()


@dataclass
class Service:
    """Just enough of `EngineFailoverService`: a status that follows what was recorded."""

    clock: Clock
    records: list[FailoverRecord] = field(default_factory=list)
    hand_back_result: str = "handed_back"
    handbacks: int = 0
    hand_back_error: Exception | None = None

    def start(self, **payload: object) -> None:
        payload.setdefault("from_engine", "claudeloop")
        payload.setdefault("probe_not_before", NOW.isoformat())
        self.records.append(FailoverRecord(FailoverKind.FAILED_OVER, NOW, payload))

    async def status(self, project_id: UUID) -> FailoverStatus:
        from vibey.domain.engine.services.failover import Failover

        return Failover.failover_policy().status(self.records)

    async def record_probe(
        self, project_id: UUID, *, engine: EngineId, ok: bool, detail: str = ""
    ) -> FailoverStatus:
        self.records.append(
            FailoverRecord(
                FailoverKind.PROBED,
                self.clock.now(),
                {"engine": engine.value, "ok": ok, "detail": detail},
            )
        )
        return await self.status(project_id)

    async def hand_back(self, project_id: UUID, **kwargs: Any) -> EngineFailoverDecision:
        if self.hand_back_error is not None:
            raise self.hand_back_error
        self.handbacks += 1
        if self.hand_back_result == "handed_back":
            self.records.append(FailoverRecord(FailoverKind.HANDED_BACK, self.clock.now(), {}))
            return EngineFailoverDecision("handed_back", next_engine=EngineId.CLAUDELOOP)
        return EngineFailoverDecision(
            self.hand_back_result, gate=GateResult(False, GateMode.HUMAN, 4, (), ())
        )


class Processes:
    def __init__(self, result: ProcessResult | Exception) -> None:
        self.result = result
        self.runs: list[tuple[Sequence[str], str, float]] = []

    def spawn(self, argv: Sequence[str], *, cwd: str) -> None:  # pragma: no cover - unused
        raise AssertionError("a probe never spawns a detached process")

    def run(self, argv: Sequence[str], *, cwd: str, timeout: float) -> ProcessResult:
        self.runs.append((argv, cwd, timeout))
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class Gates:
    def __init__(self) -> None:
        self.open: list[HumanGateRecord] = []
        self.raised: list[tuple[UUID, UUID | None, HumanGateRequest]] = []

    async def raise_gate(
        self, project_id: UUID, job_id: UUID | None, request: HumanGateRequest
    ) -> HumanGateRecord:
        self.raised.append((project_id, job_id, request))
        record = _gate_record(request.kind, project_id)
        self.open.append(record)
        return record

    async def open_for_project(self, project_id: UUID) -> tuple[HumanGateRecord, ...]:
        return tuple(self.open)


def _gate_record(kind: str, project_id: UUID = PROJECT) -> HumanGateRecord:
    return HumanGateRecord(
        gate_id=uuid4(),
        project_id=project_id,
        job_id=None,
        kind=kind,
        prompt="p",
        options=(),
        default_answer=None,
        answer=None,
        raised_at=NOW,
        timeout_at=None,
        answered_at=None,
        answered_by=None,
    )


class Notices:
    def __init__(self, error: Exception | None = None) -> None:
        self.sent: list[tuple[HumanGateRecord, dict[str, Any]]] = []
        self.error = error

    async def deliver(self, gate: HumanGateRecord, **kwargs: Any) -> object:
        if self.error is not None:
            raise self.error
        self.sent.append((gate, kwargs))
        return object()


class Workspace:
    """The private probe directory: counts how often it was made ready, and may refuse."""

    def __init__(self, error: Exception | None = None) -> None:
        self.prepared = 0
        self.error = error

    def prepare(self) -> str:
        self.prepared += 1
        if self.error is not None:
            raise self.error
        return "/private/probe"


class Log:
    def __init__(self) -> None:
        self.lines: list[tuple[str, str, dict[str, Any]]] = []

    def info(self, event: str, **fields: Any) -> None:
        self.lines.append(("info", event, fields))

    def warning(self, event: str, **fields: Any) -> None:
        self.lines.append(("warning", event, fields))


@dataclass
class Rig:
    prober: EngineFailoverProber
    service: Service
    processes: Processes
    gates: Gates
    clock: Clock
    notices: Notices | None
    log: Log
    workspace: "Workspace"


def _rig(
    *,
    result: ProcessResult | Exception = OK_RESULT,
    probeable: frozenset[EngineId] = frozenset({EngineId.CLAUDELOOP}),
    settings: FailoverSettings = SETTINGS,
    notices: Notices | None = None,
    start: bool = True,
    fail: Exception | None = None,
    **service_kwargs: Any,
) -> Rig:
    clock = Clock()
    service = Service(clock, **service_kwargs)
    if start:
        service.start()
    processes, gates, log = Processes(result), Gates(), Log()
    workspace = Workspace(fail)
    prober = EngineFailoverProber(
        service=service,  # type: ignore[arg-type]
        settings=settings,
        gate=FailoverHandoffGate(ledger=EmptyLedger()),  # type: ignore[arg-type]
        gates=gates,  # type: ignore[arg-type]
        processes=processes,
        clock=clock,
        probeable=probeable,
        workspace=workspace,
        notices=notices,  # type: ignore[arg-type]
        notification_config={"channel": "x"},
        logger=log,  # type: ignore[arg-type]
    )
    return Rig(prober, service, processes, gates, clock, notices, log, workspace)


async def test_with_no_failover_active_nothing_is_probed() -> None:
    rig = _rig(start=False)
    outcome = await rig.prober.tick(PROJECT)
    assert outcome.result == "idle" and rig.processes.runs == []


async def test_a_due_probe_runs_once_through_the_process_port_and_a_good_one_hands_back() -> None:
    rig = _rig()

    outcome = await rig.prober.tick(PROJECT)

    assert outcome.result == "handed_back"
    ((argv, cwd, timeout),) = rig.processes.runs
    assert tuple(argv) == SETTINGS.probe_argv and cwd == "/private/probe" and timeout > 0
    kinds = [record.kind for record in rig.service.records]
    assert kinds == [FailoverKind.FAILED_OVER, FailoverKind.PROBED, FailoverKind.HANDED_BACK]
    assert rig.service.records[1].payload == {
        "engine": "claudeloop",
        "ok": True,
        "detail": "success",
    }
    assert rig.service.handbacks == 1


async def test_a_failed_probe_is_recorded_and_waits_a_whole_interval() -> None:
    rig = _rig(result=ProcessResult(1, ""))

    first = await rig.prober.tick(PROJECT)

    assert first.result == "probe_failed" and "exit 1" in first.detail
    assert rig.service.handbacks == 0
    assert rig.service.records[-1].payload["ok"] is False

    rig.clock.at = NOW + timedelta(minutes=29)
    assert (await rig.prober.tick(PROJECT)).result == "not_due"
    assert len(rig.processes.runs) == 1

    rig.clock.at = NOW + timedelta(minutes=30)
    rig.processes.result = ProcessResult(0, OK_STDOUT)
    assert (await rig.prober.tick(PROJECT)).result == "handed_back"
    assert len(rig.processes.runs) == 2


async def test_a_probe_that_cannot_run_is_a_failed_probe_not_a_crash() -> None:
    rig = _rig(result=FileNotFoundError("claude"))

    outcome = await rig.prober.tick(PROJECT)

    assert outcome.result == "probe_failed"
    assert rig.service.records[-1].payload["ok"] is False
    assert "claude" in str(rig.service.records[-1].payload["detail"])


async def test_a_failover_scheduled_for_later_is_not_probed_yet() -> None:
    rig = _rig(start=False)
    rig.service.start(probe_not_before=(NOW + timedelta(minutes=10)).isoformat())

    assert (await rig.prober.tick(PROJECT)).result == "not_due"
    assert rig.processes.runs == []


async def test_an_ok_probe_already_on_record_hands_back_without_probing_again() -> None:
    rig = _rig()
    await rig.service.record_probe(PROJECT, engine=EngineId.CLAUDELOOP, ok=True)

    outcome = await rig.prober.tick(PROJECT)

    assert outcome.result == "handed_back" and rig.processes.runs == []


async def test_an_engine_no_probe_can_speak_for_is_never_probed_or_handed_back() -> None:
    rig = _rig(start=False)
    rig.service.start(from_engine="codexloop")
    assert (await rig.prober.tick(PROJECT)).result == "idle"

    rig = _rig(start=False)
    rig.service.start(from_engine="no-such-loop")
    assert (await rig.prober.tick(PROJECT)).result == "idle"
    assert rig.processes.runs == []


async def test_a_handback_whose_gate_needs_a_person_raises_a_gate_and_says_so() -> None:
    notices = Notices()
    rig = _rig(hand_back_result="parked", notices=notices)

    outcome = await rig.prober.tick(PROJECT)

    assert outcome.result == "parked"
    ((project_id, job_id, request),) = rig.gates.raised
    assert project_id == PROJECT and job_id is None  # a project-level gate, no job to park
    assert request.kind == "handback_gate_failed"
    ((gate, kwargs),) = notices.sent
    assert gate.kind == "handback_gate_failed" and kwargs["config"] == {"channel": "x"}


async def test_while_a_handback_gate_is_open_nothing_is_probed_or_handed_back() -> None:
    rig = _rig()
    rig.gates.open.append(_gate_record("handback_gate_failed"))

    outcome = await rig.prober.tick(PROJECT)

    assert outcome.result == "gated"
    assert rig.processes.runs == [] and rig.service.handbacks == 0


async def test_an_unrelated_open_gate_does_not_stop_the_probe() -> None:
    rig = _rig()
    rig.gates.open.append(_gate_record("budget_exhausted"))
    assert (await rig.prober.tick(PROJECT)).result == "handed_back"


async def test_a_notice_that_cannot_be_sent_does_not_undo_the_gate() -> None:
    rig = _rig(hand_back_result="parked", notices=Notices(error=RuntimeError("smtp down")))

    outcome = await rig.prober.tick(PROJECT)

    assert outcome.result == "parked" and len(rig.gates.raised) == 1
    assert any(level == "warning" for level, _, _ in rig.log.lines)


async def test_a_parked_handback_without_a_notice_service_still_raises_the_gate() -> None:
    rig = _rig(hand_back_result="parked")
    assert (await rig.prober.tick(PROJECT)).result == "parked"
    assert len(rig.gates.raised) == 1


async def test_a_decision_that_is_neither_a_handback_nor_a_park_changes_nothing() -> None:
    rig = _rig(hand_back_result="already")

    outcome = await rig.prober.tick(PROJECT)

    assert outcome == EngineProbeOutcome("idle", "already") and rig.gates.raised == []


async def test_a_handback_that_is_refused_is_reported_not_raised() -> None:
    rig = _rig(hand_back_error=RuntimeError("no successful probe"))

    outcome = await rig.prober.tick(PROJECT)

    assert outcome.result == "error" and "no successful probe" in outcome.detail
    assert any(level == "warning" for level, _, _ in rig.log.lines)


async def test_the_prober_never_raises_whatever_goes_wrong_underneath() -> None:
    rig = _rig()

    async def broken(project_id: UUID) -> FailoverStatus:
        raise RuntimeError("database down")

    rig.service.status = broken  # type: ignore[method-assign]

    outcome = await rig.prober.tick(PROJECT)

    assert outcome.result == "error" and "database down" in outcome.detail


async def test_an_error_without_a_logger_is_still_an_outcome() -> None:
    rig = _rig(hand_back_error=RuntimeError("boom"))
    rig.prober._logger = None  # type: ignore[attr-defined]
    assert (await rig.prober.tick(PROJECT)).result == "error"


def test_the_prober_satisfies_its_interface() -> None:
    assert isinstance(_rig().prober, EngineFailoverProberInterface)


async def test_the_probe_directory_is_made_ready_before_every_probe() -> None:
    rig = _rig(result=ProcessResult(1, ""))

    await rig.prober.tick(PROJECT)
    rig.clock.at = NOW + timedelta(minutes=31)
    await rig.prober.tick(PROJECT)

    assert rig.workspace.prepared == 2 and len(rig.processes.runs) == 2


async def test_a_probe_directory_that_cannot_be_made_safe_means_no_probe_runs() -> None:
    rig = _rig(fail=PermissionError("not owned by this user"))

    outcome = await rig.prober.tick(PROJECT)

    assert outcome.result == "probe_failed" and "not owned" in outcome.detail
    assert rig.processes.runs == [] and rig.service.handbacks == 0


async def test_a_notice_that_cannot_be_sent_is_survived_without_a_logger() -> None:
    rig = _rig(hand_back_result="parked", notices=Notices(error=RuntimeError("smtp down")))
    rig.prober._logger = None  # noqa: SLF001 -- the logger is optional

    outcome = await rig.prober.tick(PROJECT)

    assert outcome.result == "parked" and len(rig.gates.raised) == 1
