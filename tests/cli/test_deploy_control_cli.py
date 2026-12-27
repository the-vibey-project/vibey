# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey deploy plan | cancel | rollback` over the in-memory application."""

import asyncio
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.application.test_deploy_execute_handler import _sample_spec
from tests.cli.ops_support import invoke, memory_app
from tests.fakes.app import InMemoryApp
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.cli.engine.services.deploy_plan_presenter import DeployPlanPresenter
from vibey.cli.engine.services.interfaces.deploy_plan_presenter_interface import (
    DeployPlanPresenterInterface,
)
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.file_deployment_state_repository import (
    FileDeploymentStateRepository,
)

__all__ = ["memory_app"]

JOB = uuid4()


def test_the_presenter_says_only_what_is_recorded() -> None:
    presenter = DeployPlanPresenter()
    budget = "  • Budget:  not estimated"

    pending = presenter.lines("demo", JOB, None)
    unknown = presenter.lines("demo", JOB, {"previewed": False, "reason": "no preview"})
    safe = presenter.lines(
        "demo",
        JOB,
        {
            "previewed": True,
            "is_safe_for_automated_apply": True,
            "changes": [{"action": "create"}, "noise"],
            "has_destructive_deletions": False,
            "blocking_reasons": [],
        },
    )
    blocked = presenter.lines(
        "demo",
        JOB,
        {
            "previewed": True,
            "changes": [{"action": "delete"}],
            "has_destructive_deletions": True,
            "blocking_reasons": ["drops a database"],
        },
    )
    malformed = presenter.lines(
        "demo", JOB, {"previewed": True, "changes": "x", "blocking_reasons": None}
    )

    assert isinstance(presenter, DeployPlanPresenterInterface)
    assert pending[0] == "Plan Evaluation for demo:"
    assert str(JOB) in pending[1]
    assert "PENDING" in pending[2]
    assert unknown[2] == "  • Status:  UNKNOWN — no preview"
    assert safe[2:5] == [
        "  • Status:  SAFE",
        "  • Changes: 1 create, 0 modify, 0 delete, 0 unchanged",
        "  • Destructive Deletions: no",
    ]
    assert blocked[2] == "  • Status:  BLOCKED"
    assert blocked[-3:-1] == [
        "  • Destructive Deletions: yes",
        "  • Blocking: drops a database",
    ]
    assert malformed[3] == "  • Changes: 0 create, 0 modify, 0 delete, 0 unchanged"
    assert not any("Blocking:" in line for line in malformed)
    assert all(lines[-1].startswith(budget) for lines in (pending, unknown, safe, blocked))


async def _seed(app: InMemoryApp, repo: Path, phase: Phase) -> UUID:
    async with app.open_app() as resources:
        project = await resources.projects.create("demo", repo, max_cycles=3, config={})
        await resources.projects.transition(project.project_id, expected=Phase.INTAKE, to=phase)
        return project.project_id


async def _jobs(app: InMemoryApp, project_id: UUID, kind: str) -> list[JobRecord]:
    async with app.open_app() as resources:
        return list(await resources.jobs.list_for_cycle(project_id, cycle=1, kind=kind))


async def _record(
    app: InMemoryApp, project_id: UUID, kind: EventKind, payload: dict[str, object], job_id: UUID
) -> None:
    async with app.open_app() as resources:
        await resources.ledger.append(
            LedgerEventDraft(
                project_id=project_id,
                cycle=1,
                phase=Phase.DEPLOY_DESIGN,
                kind=kind,
                engine_id=None,
                job_id=job_id,
                causation_id=None,
                correlation_id=project_id,
                provenance=Provenance.TRUSTED,
                produced_at=resources.clock.now(),
                payload=payload,
                digest=Ledger.digest_event(payload),
            )
        )


def test_plan_queues_one_job_and_shows_the_recorded_evaluation(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    project_id = asyncio.run(_seed(memory_app, tmp_path, Phase.DEPLOY_DESIGN))
    asyncio.run(FileDeploymentStateRepository(tmp_path).save_spec(project_id, _sample_spec()))

    first = invoke(memory_app, ["deploy", "plan", str(project_id)])
    (job,) = asyncio.run(_jobs(memory_app, project_id, "deploy.plan"))
    asyncio.run(
        _record(
            memory_app,
            project_id,
            EventKind.DECISION_RECORDED,
            {
                "decision": "deployment_plan_evaluated",
                "previewed": True,
                "is_safe_for_automated_apply": True,
                "changes": [{"action": "create"}],
            },
            job.id,
        )
    )
    second = invoke(memory_app, ["deploy", "plan"])

    assert first.exit_code == 0 and "Status:  PENDING" in first.output
    assert "Status:  SAFE" in second.output and "Changes: 1 create" in second.output
    assert len(asyncio.run(_jobs(memory_app, project_id, "deploy.plan"))) == 1


def test_plan_without_a_spec_exits_3(memory_app: InMemoryApp, tmp_path: Path) -> None:
    project_id = asyncio.run(_seed(memory_app, tmp_path, Phase.DEPLOY_DESIGN))

    result = invoke(memory_app, ["deploy", "plan", str(project_id)])

    assert result.exit_code == 3
    assert "needs a deployment spec" in result.output


def test_cancel_queues_one_cancel(memory_app: InMemoryApp, tmp_path: Path) -> None:
    project_id = asyncio.run(_seed(memory_app, tmp_path, Phase.DEPLOY_EXECUTE))

    result = invoke(memory_app, ["deploy", "cancel", str(project_id)])
    invoke(memory_app, ["deploy", "cancel"])

    assert result.exit_code == 0 and "cancel requested for demo" in result.output
    assert len(asyncio.run(_jobs(memory_app, project_id, "deploy.cancel"))) == 1


def test_cancel_outside_a_deployment_phase_exits_3(memory_app: InMemoryApp, tmp_path: Path) -> None:
    project_id = asyncio.run(_seed(memory_app, tmp_path, Phase.BUILD))

    result = invoke(memory_app, ["deploy", "cancel", str(project_id)])

    assert result.exit_code == 3
    assert "deploy_design, deploy_execute or deploy_review" in result.output


def test_rollback_queues_from_the_verified_state(memory_app: InMemoryApp, tmp_path: Path) -> None:
    project_id = asyncio.run(_seed(memory_app, tmp_path, Phase.DEPLOY_REVIEW))
    refused = invoke(memory_app, ["deploy", "rollback", str(project_id)])
    asyncio.run(
        _record(
            memory_app,
            project_id,
            EventKind.ARTIFACT_PRODUCED,
            {"artifact_type": "deployment_verification", "spec_digest": "abcdef0123456789"},
            uuid4(),
        )
    )

    result = invoke(memory_app, ["deploy", "rollback", str(project_id)])

    assert refused.exit_code == 3 and "whose spec was recorded" in refused.output
    assert "from spec digest abcdef012345)" in result.output
    (job,) = asyncio.run(_jobs(memory_app, project_id, "deploy.rollback"))
    assert dict(job.payload) == {"from_spec_digest": "abcdef0123456789"}


@pytest.mark.parametrize("verb", ["plan", "cancel", "rollback"])
def test_each_verb_needs_a_known_project(memory_app: InMemoryApp, verb: str) -> None:
    empty = invoke(memory_app, ["deploy", verb])
    unknown = invoke(memory_app, ["deploy", verb, str(uuid4())])

    assert empty.exit_code == 1 and "no projects found" in empty.output
    assert unknown.exit_code == 1 and "unknown project" in unknown.output
