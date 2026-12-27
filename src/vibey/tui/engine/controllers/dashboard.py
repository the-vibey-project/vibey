# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.services.interfaces.engine_health_repository_interface import (
    EngineHealthRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.project_repository_interface import (
    ProjectRepositoryInterface,
)
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.evidence_source import EvidenceSource
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.job import StoredJobState
from vibey.domain.engine.services.phase_support import StoredPhase
from vibey.domain.engine.services.queue_record_policy import QueueRecordPolicy
from vibey.domain.engine.services.status_claim import StatusClaim
from vibey.domain.engine.services.worktree_naming import WorktreeNaming
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.tui.engine.controllers.interfaces.dashboard_interface import DashboardInterface
from vibey.tui.engine.models.dashboard_state import DashboardState


class Dashboard(DashboardInterface):
    """Live dashboard TUI implemented with Textual."""

    @staticmethod
    def format_circuit_summary(circuits: Mapping[str, str] | Sequence[EngineHealthRecord]) -> str:
        lines: list[str] = []
        if isinstance(circuits, Mapping):
            for engine, state in sorted(circuits.items()):
                lines.append(f"  • {engine}: {state}")
        else:
            for record in circuits:
                state_str = (
                    record.circuit.value
                    if hasattr(record.circuit, "value")
                    else str(record.circuit)
                )
                extra = f" (fails={record.consecutive_fail}, cost=${record.cost_usd_cycle:.2f})"
                lines.append(f"  • {record.engine_id}: {state_str}{extra}")
        return "\n".join(lines) if lines else "  (no engines recorded)"

    @staticmethod
    def format_queue_summary(queue: Mapping[StoredJobState, int]) -> str:
        lines: list[str] = []
        for state in (
            JobState.READY,
            JobState.LEASED,
            JobState.AWAITING_HUMAN,
            JobState.AWAITING_CAPACITY,
            JobState.SUCCEEDED,
            JobState.FAILED,
        ):
            count = queue.get(state, 0)
            lines.append(f"  • {state.name}: {count}")
        lines.extend(
            f"  {state.value}: {count}"
            for state, count in queue.items()
            if not isinstance(state, JobState)
        )
        return "\n".join(lines)

    @staticmethod
    def format_event_row(event: LedgerEvent) -> str:
        ts = event.produced_at.strftime("%H:%M:%S")
        engine = f"[{event.engine_id.value}]" if event.engine_id else ""
        phase = event.phase.name if isinstance(event.phase, Phase) else event.phase.value
        return f"#{event.seq:<4} {ts} [{phase}] {event.kind.value} {engine}"

    @staticmethod
    async def fetch_dashboard_state(
        *,
        projects: ProjectRepositoryInterface,
        jobs: JobRepositoryInterface,
        health: EngineHealthRepositoryInterface,
        ledger: PostgresLedgerRepositoryInterface,
        project_id: UUID,
        observed_at: datetime | None = None,
    ) -> DashboardState:
        # A caller with a composed clock passes it; a direct caller gets the wall clock.
        cutoff = observed_at if observed_at is not None else datetime.now(UTC)
        project = await projects.get(project_id)
        if project is None:
            raise ValueError(f"unknown project {project_id}")

        queue_depth = await jobs.queue_depth(project_id)
        circuits = await health.list_for_project(project_id)
        events = await ledger.all_for_project(project_id)

        # Determine visual and deployment decisions from ledger events
        visual_dec: str | None = None
        deploy_dec: str | None = None
        for ev in events:
            if not ev.interpretable:
                continue
            if ev.kind == EventKind.VISUAL_DESIGN_OPTED_IN:
                visual_dec = "OPTED_IN"
            elif ev.kind == EventKind.VISUAL_DESIGN_DECLINED:
                visual_dec = "DECLINED"
            elif ev.kind == EventKind.VISUAL_DESIGN_ACCEPTED:
                visual_dec = "ACCEPTED"
            elif ev.kind == EventKind.VISUAL_DESIGN_WAIVED:
                visual_dec = "WAIVED"
            elif ev.kind == EventKind.DEPLOYMENT_OPTED_IN:
                deploy_dec = "OPTED_IN"
            elif ev.kind == EventKind.DEPLOYMENT_DECLINED:
                deploy_dec = "DECLINED"

        # Scan active worktrees: this project's own, for its current cycle -- another
        # project in the same repository keeps its worktrees under another root.
        managed_root = (
            project.repo_path / WorktreeNaming(project.project_id, project.cycle).managed_root
        )
        worktrees: list[str] = []
        if managed_root.exists():
            worktrees = sorted([p.name for p in managed_root.iterdir() if p.is_dir()])

        # Recent tail (last 15 events)
        tail = events[-15:] if len(events) > 15 else events

        status, detail = StatusClaim.status_policy().for_project(project.phase, queue_depth)
        ledger_position = f"ledger through seq {events[-1].seq}" if events else "ledger empty"
        claim = StatusClaim(
            subject=f"project {project.project_id}",
            status=status,
            source=EvidenceSource.STORE_SNAPSHOT,
            locator=f"project, job and engine_health rows; {ledger_position}",
            scope=f"cycle {project.cycle}",
            cutoff=cutoff,
            detail=detail,
        )

        return DashboardState(
            project_id=project.project_id,
            project_name=project.name,
            repo_path=project.repo_path,
            phase=project.phase,
            cycle=project.cycle,
            max_cycles=project.max_cycles,
            visual_decision=visual_dec,
            deployment_decision=deploy_dec,
            queue_depth=queue_depth,
            circuits=circuits,
            active_worktrees=tuple(worktrees),
            ledger_tail=tuple(tail),
            evidence=(claim,),
        )

    @staticmethod
    def build_replay_states(
        project: Any,
        events: Sequence[LedgerEvent],
    ) -> list[DashboardState]:
        """Reconstructs state history step-by-step from ledger events."""
        states: list[DashboardState] = []

        current_phase: StoredPhase = Phase.INTAKE
        current_cycle = 1
        visual_decision: str | None = None
        deployment_decision: str | None = None
        queue_counts: dict[StoredJobState, int] = {s: 0 for s in JobState}
        circuits: list[EngineHealthRecord] = []
        active_worktrees: list[str] = []
        tail: list[LedgerEvent] = []

        initial_state = DashboardState(
            project_id=project.project_id,
            project_name=project.name,
            repo_path=project.repo_path,
            phase=current_phase,
            cycle=current_cycle,
            max_cycles=project.max_cycles,
            visual_decision=visual_decision,
            deployment_decision=deployment_decision,
            queue_depth=dict(queue_counts),
            circuits=tuple(circuits),
            active_worktrees=tuple(active_worktrees),
            ledger_tail=(),
        )
        states.append(initial_state)

        for ev in events:
            tail.append(ev)
            # A queue record carries its job's phase and cycle, not the project's.
            if not QueueRecordPolicy().describes_a_job(ev.kind):
                current_phase = ev.phase
                current_cycle = ev.cycle

            if ev.kind == EventKind.VISUAL_DESIGN_OPTED_IN:
                visual_decision = "OPTED_IN"
            elif ev.kind in {EventKind.VISUAL_DESIGN_WAIVED, EventKind.VISUAL_DESIGN_DECLINED}:
                visual_decision = "WAIVED"
            elif ev.kind == EventKind.DEPLOYMENT_OPTED_IN:
                deployment_decision = "OPTED_IN"
            elif ev.kind == EventKind.DEPLOYMENT_DECLINED:
                deployment_decision = "DECLINED"

            # A time with no zone cannot bound a claim, and a zone is never invented.
            evidence: tuple[StatusClaim, ...] = ()
            if ev.produced_at.utcoffset() is not None:
                status, detail = StatusClaim.status_policy().for_project(
                    current_phase, queue_counts
                )
                evidence = (
                    StatusClaim(
                        subject=f"project {project.project_id}",
                        status=status,
                        source=EvidenceSource.EVENT_STREAM,
                        locator=f"ledger through seq {ev.seq}",
                        scope=f"cycle {ev.cycle}",
                        cutoff=ev.produced_at,
                        detail=detail,
                    ),
                )

            snap = DashboardState(
                project_id=project.project_id,
                project_name=project.name,
                repo_path=project.repo_path,
                phase=current_phase,
                cycle=current_cycle,
                max_cycles=project.max_cycles,
                visual_decision=visual_decision,
                deployment_decision=deployment_decision,
                queue_depth=dict(queue_counts),
                circuits=tuple(circuits),
                active_worktrees=tuple(active_worktrees),
                ledger_tail=tuple(tail[-20:]),
                evidence=evidence,
            )
            states.append(snap)

        return states
