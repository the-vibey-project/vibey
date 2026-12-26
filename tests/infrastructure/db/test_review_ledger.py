# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from pathlib import Path
from uuid import uuid4

import asyncpg

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_project_repository import (
    PostgresProjectRepository,
)
from vibey.infrastructure.engine.repositories.postgres_review_ledger import PostgresReviewLedger


async def test_postgres_review_ledger(migrated_pool: asyncpg.Pool, tmp_path: Path) -> None:
    projects = PostgresProjectRepository(migrated_pool, orm=migrated_pool)
    project = await projects.create("review-proj", tmp_path, max_cycles=5, config={})
    ledger_repo = PostgresLedgerRepository(migrated_pool)
    review_ledger = PostgresReviewLedger(ledger_repo)

    job_id = uuid4()
    await review_ledger.append_event(
        project.project_id,
        1,
        job_id,
        EventKind.ARTIFACT_PRODUCED,
        {"artifact_id": "review-demo", "cycle": 1},
    )

    events = await review_ledger.all_for_project(project.project_id)
    assert len(events) == 1
    assert events[0].kind == EventKind.ARTIFACT_PRODUCED
    assert events[0].phase == Phase.REVIEW


async def test_postgres_review_ledger_parameterized_phase(
    migrated_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """The same adapter serves the deploy stage set with its own phase --
    DEPLOY_* events must never be mislabeled as REVIEW in the ledger."""
    projects = PostgresProjectRepository(migrated_pool, orm=migrated_pool)
    project = await projects.create("deploy-review-proj", tmp_path, max_cycles=5, config={})
    ledger_repo = PostgresLedgerRepository(migrated_pool)
    deploy_ledger = PostgresReviewLedger(ledger_repo, phase=Phase.DEPLOY_REVIEW)

    await deploy_ledger.append_event(
        project.project_id,
        1,
        uuid4(),
        EventKind.ARTIFACT_PRODUCED,
        {"artifact_id": "deploy-demo", "cycle": 1},
    )

    events = await deploy_ledger.all_for_project(project.project_id)
    assert len(events) == 1
    assert events[0].phase == Phase.DEPLOY_REVIEW
