# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.fakes.app import InMemoryApp
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.evidence_source import EvidenceSource
from vibey.domain.engine.models.evidence_status import EvidenceStatus
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_event_kind import UnrecognizedEventKind
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.status_claim import StatusClaim
from vibey.tui.engine.controllers.dashboard import Dashboard
from vibey.tui.engine.models.dashboard_state import DashboardState
from vibey.tui.engine.services.vibey_dashboard_app import VibeyDashboardApp
from vibey.tui.engine.services.vibey_replay_app import VibeyReplayApp


def test_format_helpers() -> None:
    circuits = {
        "claudeloop": "closed",
        "codexloop": "open",
    }
    summary = Dashboard.format_circuit_summary(circuits)
    assert "claudeloop: closed" in summary
    assert "codexloop: open" in summary

    queue = {
        JobState.READY: 2,
        JobState.LEASED: 1,
        JobState.AWAITING_HUMAN: 0,
        JobState.AWAITING_CAPACITY: 0,
        JobState.SUCCEEDED: 5,
        JobState.FAILED: 0,
    }
    q_summary = Dashboard.format_queue_summary(queue)
    assert "READY: 2" in q_summary
    assert "LEASED: 1" in q_summary
    assert "SUCCEEDED: 5" in q_summary

    event = LedgerEvent(
        event_id=uuid4(),
        project_id=uuid4(),
        cycle=1,
        phase=Phase.BUILD,
        seq=42,
        kind=EventKind.SAVEPOINT_CREATED,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=None,
        provenance=Provenance.AGENT,
        produced_at=datetime(2026, 8, 15, 12, 0, tzinfo=UTC),
        payload={"commit": "abc1234"},
        digest="sha256:test",
    )
    row = Dashboard.format_event_row(event)
    assert "#42" in row
    assert "BUILD" in row
    assert "SavePointCreated" in row


@pytest.mark.asyncio
async def test_dashboard_app_renders_state() -> None:
    project_id = uuid4()
    state = DashboardState(
        project_id=project_id,
        project_name="my-demo-app",
        repo_path=Path("/tmp/demo"),
        phase=Phase.BUILD,
        cycle=1,
        max_cycles=10,
        visual_decision="OPTED_IN",
        deployment_decision="DECLINED",
        queue_depth={
            JobState.READY: 3,
            JobState.LEASED: 1,
            JobState.AWAITING_HUMAN: 0,
            JobState.AWAITING_CAPACITY: 0,
            JobState.SUCCEEDED: 4,
            JobState.FAILED: 0,
        },
        circuits=(
            EngineHealthRecord(
                project_id=project_id,
                engine_id="claudeloop",
                installed=True,
                version="1.0.0",
                conformance_ok=True,
                conformance_at=datetime.now(UTC),
                auth_ok_at=datetime.now(UTC),
                circuit=CircuitState.CLOSED,
                capacity_state=None,
                resets_at=None,
                probe_next_at=None,
                probe_attempt=0,
                consecutive_fail=0,
                ewma_failure=0.0,
                cost_usd_cycle=1.25,
                selected_count=4,
            ),
        ),
        active_worktrees=("c1-item-001", "c1-integration"),
        ledger_tail=(
            LedgerEvent(
                event_id=uuid4(),
                project_id=project_id,
                cycle=1,
                phase=Phase.BUILD,
                seq=10,
                kind=EventKind.TURN_COMPLETED,
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=None,
                provenance=Provenance.AGENT,
                produced_at=datetime(2026, 8, 15, 12, 1, tzinfo=UTC),
                payload={"tokens": 500},
                digest="sha256:tail",
            ),
        ),
    )

    app = VibeyDashboardApp(initial_state=state)
    async with app.run_test() as pilot:
        # Give textual time to mount widgets
        await pilot.pause()
        assert app.is_running
        # Check that widgets have rendered expected contents
        status_panel = app.query_one("#status-panel")
        assert "my-demo-app" in str(status_panel.render())
        assert "BUILD" in str(status_panel.render())

        queue_panel = app.query_one("#queue-panel")
        assert "READY: 3" in str(queue_panel.render())

        circuits_panel = app.query_one("#circuits-panel")
        assert "claudeloop" in str(circuits_panel.render())

        worktrees_panel = app.query_one("#worktrees-panel")
        assert "c1-item-001" in str(worktrees_panel.render())

        ledger_panel = app.query_one("#ledger-panel")
        assert "#10" in str(ledger_panel.render())


@pytest.mark.integration
@pytest.mark.asyncio
async def test_fetch_dashboard_state_from_db(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os

    import asyncpg

    from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
    from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
    from vibey.domain.engine.services.job import Job
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
    from vibey.tui.engine.controllers.dashboard import Dashboard

    url = os.environ.get(
        "VIBEY_TEST_DATABASE_URL",
        f"postgresql://{os.environ.get('USER', 'postgres')}@localhost:5432/vibey_test",
    )
    monkeypatch.setenv("VIBEY_PG_URL", url)

    conn = await asyncpg.connect(BootstrapSupport.database_url())
    await conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
    await conn.execute("CREATE SCHEMA IF NOT EXISTS public")

    await conn.close()

    async with BootstrapSupport.build_app() as resources:
        project = await resources.projects.create(
            "tui-test-proj",
            tmp_path,
            max_cycles=5,
            config={"project": {"name": "tui-test-proj"}},
        )
        health_repo = resources.engine_health_repo
        await health_repo.upsert(
            EngineHealthRecord(
                project_id=project.project_id,
                engine_id="claudeloop",
                installed=True,
                version="1.0.0",
                conformance_ok=True,
                conformance_at=datetime.now(UTC),
                auth_ok_at=datetime.now(UTC),
                circuit=CircuitState.CLOSED,
                capacity_state=None,
                resets_at=None,
                probe_next_at=None,
                probe_attempt=0,
                consecutive_fail=0,
                ewma_failure=0.0,
                cost_usd_cycle=0.50,
                selected_count=2,
            )
        )
        await resources.jobs.enqueue(
            EnqueueRequest(
                project_id=project.project_id,
                cycle=project.cycle,
                phase=Phase.INTAKE,
                kind="test.job",
                idempotency_key=Job.idempotency_key(
                    project.project_id, project.cycle, "test.job", "1"
                ),
                requirement={},
            )
        )
        await resources.ledger.append(
            LedgerEventDraft(
                project_id=project.project_id,
                cycle=project.cycle,
                phase=Phase.INTAKE,
                kind=EventKind.VISUAL_DESIGN_OPTED_IN,
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=project.project_id,
                provenance=Provenance.TRUSTED,
                produced_at=datetime.now(UTC),
                payload={"choice": "opt_in"},
                digest="test-digest",
            )
        )

        state = await Dashboard.fetch_dashboard_state(
            projects=resources.projects,
            jobs=resources.jobs,
            health=health_repo,
            ledger=resources.ledger,
            project_id=project.project_id,
        )
        assert state.project_name == "tui-test-proj"
        assert state.visual_decision == "OPTED_IN"
        assert state.queue_depth[JobState.READY] == 1
        assert len(state.circuits) == 1
        assert len(state.ledger_tail) == 1


@pytest.mark.asyncio
async def test_dashboard_refresh_action() -> None:
    project_id = uuid4()
    state1 = DashboardState(
        project_id=project_id,
        project_name="proj-1",
        repo_path=Path("/tmp/demo"),
        phase=Phase.INTAKE,
        cycle=1,
        max_cycles=10,
        visual_decision=None,
        deployment_decision=None,
        queue_depth={s: 0 for s in JobState},
        circuits=(),
        active_worktrees=(),
        ledger_tail=(),
    )
    state2 = DashboardState(
        project_id=project_id,
        project_name="proj-1",
        repo_path=Path("/tmp/demo"),
        phase=Phase.DESIGN,
        cycle=1,
        max_cycles=10,
        visual_decision="OPTED_IN",
        deployment_decision=None,
        queue_depth={s: 0 for s in JobState},
        circuits=(),
        active_worktrees=(),
        ledger_tail=(),
    )
    current = state1

    def fetcher() -> DashboardState:
        return current

    app = VibeyDashboardApp(initial_state=state1, state_fetcher=fetcher, refresh_interval=0.1)
    async with app.run_test() as pilot:
        await pilot.pause()
        status_panel = app.query_one("#status-panel")
        assert "INTAKE" in str(status_panel.render())

        current = state2
        app.action_refresh()
        await pilot.pause()
        assert "DESIGN" in str(status_panel.render())


@pytest.mark.asyncio
async def test_build_replay_states_and_replay_app() -> None:
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.tui.engine.controllers.dashboard import Dashboard
    from vibey.tui.engine.services.vibey_replay_app import VibeyReplayApp

    project_id = uuid4()
    project = ProjectRecord(
        project_id=project_id,
        name="replay-test",
        repo_path=Path("/tmp/repo"),
        phase=Phase.BUILD,
        cycle=2,
        max_cycles=5,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
        config={},
    )

    ev1 = LedgerEvent(
        seq=1,
        event_id=uuid4(),
        project_id=project_id,
        cycle=1,
        phase=Phase.INTAKE,
        kind=EventKind.QUESTION_ASKED,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=project_id,
        provenance=Provenance.TRUSTED,
        produced_at=datetime.now(UTC),
        payload={"question_id": "q1"},
        digest="d1",
    )
    ev2 = LedgerEvent(
        seq=2,
        event_id=uuid4(),
        project_id=project_id,
        cycle=1,
        phase=Phase.DESIGN,
        kind=EventKind.PHASE_TRANSITIONED,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=project_id,
        provenance=Provenance.TRUSTED,
        produced_at=datetime.now(UTC),
        payload={"phase": "design"},
        digest="d2",
    )

    states = Dashboard.build_replay_states(project, [ev1, ev2])
    assert len(states) == 3
    assert states[0].phase == Phase.INTAKE
    assert states[1].phase == Phase.INTAKE
    assert states[2].phase == Phase.DESIGN

    app = VibeyReplayApp(states=states)
    async with app.run_test() as pilot:
        await pilot.pause()
        panel = app.query_one("#status-panel")
        assert "REPLAY" in str(panel.render())
        assert "Step 0/2" in str(panel.render())

        # Step forward
        app.action_next_step()
        await pilot.pause()
        assert "Step 1/2" in str(panel.render())

        # Step forward to step 2 (DESIGN)
        app.action_next_step()
        await pilot.pause()
        assert "Step 2/2" in str(panel.render())
        assert "DESIGN" in str(panel.render())

        # Step backward
        app.action_prev_step()
        await pilot.pause()
        assert "Step 1/2" in str(panel.render())


def test_the_dashboard_shows_and_steps_past_a_kind_this_vibey_does_not_know() -> None:
    """vibey#275: a newer vibey's event appears in the tail under its own kind
    and moves none of the decisions the dashboard derives from known kinds."""
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.tui.engine.controllers.dashboard import Dashboard

    project_id = uuid4()
    project = ProjectRecord(
        project_id=project_id,
        name="replay-newer-kind",
        repo_path=Path("/tmp/repo"),
        phase=Phase.BUILD,
        cycle=1,
        max_cycles=5,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
        config={},
    )
    opted_in = LedgerEvent(
        seq=1,
        event_id=uuid4(),
        project_id=project_id,
        cycle=1,
        phase=Phase.DESIGN,
        kind=EventKind.VISUAL_DESIGN_OPTED_IN,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=project_id,
        provenance=Provenance.TRUSTED,
        produced_at=datetime(2026, 9, 18, 12, 0, tzinfo=UTC),
        payload={},
        digest="d1",
    )
    newer = LedgerEvent(
        seq=2,
        event_id=uuid4(),
        project_id=project_id,
        cycle=1,
        phase=Phase.DESIGN,
        kind=UnrecognizedEventKind("VisualDesignRevoked"),
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=project_id,
        provenance=Provenance.TRUSTED,
        produced_at=datetime(2026, 9, 18, 12, 1, tzinfo=UTC),
        payload={},
        digest="d2",
    )

    assert "VisualDesignRevoked" in Dashboard.format_event_row(newer)
    states = Dashboard.build_replay_states(project, [opted_in, newer])
    assert states[-1].visual_decision == "OPTED_IN"
    assert states[-1].ledger_tail[-1] is newer


CUTOFF = datetime(2026, 9, 22, 15, 10, tzinfo=UTC)


def _claim(subject: str = "project p") -> StatusClaim:
    return StatusClaim(
        subject=subject,
        status=EvidenceStatus.ACTIVE,
        source=EvidenceSource.STORE_SNAPSHOT,
        locator="project, job and engine_health rows; ledger empty",
        scope="cycle 1",
        cutoff=CUTOFF,
        detail="ready 1, leased 0",
    )


def _bare_state(*, evidence: tuple[StatusClaim, ...] = ()) -> DashboardState:
    return DashboardState(
        project_id=uuid4(),
        project_name="evidence",
        repo_path=Path("."),
        phase=Phase.BUILD,
        cycle=1,
        max_cycles=1,
        visual_decision=None,
        deployment_decision=None,
        queue_depth={},
        circuits=(),
        active_worktrees=(),
        ledger_tail=(),
        evidence=evidence,
    )


def test_a_state_without_evidence_says_unknown() -> None:
    assert _bare_state().evidence == ()
    assert _bare_state().status_line == "unknown (no evidence read yet)"


def test_the_status_line_is_the_first_claims_rendering() -> None:
    first, second = _claim(), _claim("project q")

    assert _bare_state(evidence=(first, second)).status_line == first.render()


@pytest.mark.asyncio
async def test_fetch_records_a_store_snapshot_claim_at_the_given_cutoff(tmp_path: Path) -> None:
    app = InMemoryApp()
    async with app.open_app() as resources:
        project = await resources.projects.create("evidence", tmp_path, max_cycles=1, config={})
        await resources.jobs.enqueue(
            EnqueueRequest(
                project_id=project.project_id,
                cycle=project.cycle,
                phase=Phase.DESIGN,
                kind="design.interview",
                idempotency_key=Job.idempotency_key(
                    project.project_id, project.cycle, "design.interview", "1"
                ),
            )
        )

        state = await Dashboard.fetch_dashboard_state(
            projects=resources.projects,
            jobs=resources.jobs,
            health=resources.engine_health_repo,
            ledger=resources.ledger,
            project_id=project.project_id,
            observed_at=CUTOFF,
        )
        unclocked = await Dashboard.fetch_dashboard_state(
            projects=resources.projects,
            jobs=resources.jobs,
            health=resources.engine_health_repo,
            ledger=resources.ledger,
            project_id=project.project_id,
        )

    (claim,) = state.evidence
    assert claim.subject == f"project {project.project_id}"
    assert claim.status is EvidenceStatus.ACTIVE
    assert claim.detail == "ready 1, leased 0"
    assert claim.source is EvidenceSource.STORE_SNAPSHOT
    assert claim.scope == "cycle 1"
    assert claim.cutoff == CUTOFF
    assert claim.locator.startswith("project, job and engine_health rows; ledger")
    assert unclocked.evidence[0].cutoff > CUTOFF


def _replay_event(seq: int, produced_at: datetime, project_id: UUID) -> LedgerEvent:
    return LedgerEvent(
        seq=seq,
        event_id=uuid4(),
        project_id=project_id,
        cycle=3,
        phase=Phase.DESIGN,
        kind=EventKind.QUESTION_ASKED,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=project_id,
        provenance=Provenance.TRUSTED,
        produced_at=produced_at,
        payload={},
        digest=f"d{seq}",
    )


def _replay_project() -> ProjectRecord:
    return ProjectRecord(
        project_id=uuid4(),
        name="replay",
        repo_path=Path("."),
        phase=Phase.BUILD,
        cycle=3,
        max_cycles=5,
        created_at=CUTOFF,
        updated_at=CUTOFF,
        config={},
    )


def test_replay_states_carry_event_stream_evidence() -> None:
    project = _replay_project()

    states = Dashboard.build_replay_states(project, [_replay_event(7, CUTOFF, project.project_id)])

    assert states[0].evidence == ()
    (claim,) = states[1].evidence
    assert claim.subject == f"project {project.project_id}"
    assert claim.source is EvidenceSource.EVENT_STREAM
    assert claim.locator == "ledger through seq 7"
    assert claim.scope == "cycle 3"
    assert claim.cutoff == CUTOFF


def test_a_naive_event_time_gives_a_replay_state_no_evidence() -> None:
    project = _replay_project()
    naive = CUTOFF.replace(tzinfo=None)

    states = Dashboard.build_replay_states(project, [_replay_event(1, naive, project.project_id)])

    assert states[1].evidence == ()


@pytest.mark.asyncio
async def test_the_status_panel_and_the_replay_show_the_status_line() -> None:
    state = _bare_state(evidence=(_claim(),))
    for app in (
        VibeyDashboardApp(initial_state=state),
        VibeyReplayApp(states=[state]),
    ):
        async with app.run_test(size=(240, 60)) as pilot:
            await pilot.pause()
            rendered = " ".join(str(app.query_one("#status-panel").render()).split())
            assert "Status:" in rendered
            assert "source: store-snapshot" in rendered
