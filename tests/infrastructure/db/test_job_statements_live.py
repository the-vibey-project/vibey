# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Core job statements against a real database: what they write and read (#592)."""

from uuid import UUID

from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.job_row_mapper import JobRowMapper
from vibey.infrastructure.engine.repositories.job_statements import JobStatements

STATEMENTS = JobStatements()


async def test_an_enqueue_reads_back_as_the_repository_reads_it(
    migrated_pool: MigratedDatabase, project_id: UUID
) -> None:
    request = EnqueueRequest(
        project_id=project_id,
        cycle=1,
        phase=Phase.BUILD,
        kind="build.implement",
        idempotency_key="k",
        payload={"subject": "s"},
    )
    async with migrated_pool.transaction() as conn:
        first = (await conn.execute(STATEMENTS.insert_job(request))).mappings().one()
        again = (await conn.execute(STATEMENTS.insert_job(request))).mappings().first()
        parent = (await conn.execute(STATEMENTS.id_by_key(project_id, "k"))).scalar_one()
        child = EnqueueRequest(
            project_id=project_id, cycle=1, phase=Phase.BUILD, kind="other", idempotency_key="c"
        )
        other = (await conn.execute(STATEMENTS.insert_job(child))).mappings().one()
        await conn.execute(STATEMENTS.insert_dependency(other["id"], parent))
        await conn.execute(STATEMENTS.insert_dependency(other["id"], parent))
        await conn.execute(STATEMENTS.notify_ready(project_id))

    rows = JobRowMapper(lenient=False)
    async with migrated_pool.connect() as conn:
        one = (await conn.execute(STATEMENTS.get(first["id"]))).mappings().one()
        keyed = (await conn.execute(STATEMENTS.by_key(project_id, "k"))).mappings().one()
        listed = (
            (
                await conn.execute(
                    STATEMENTS.list_for_cycle(project_id, cycle=1, kind="build.implement")
                )
            )
            .mappings()
            .all()
        )
        unsettled = await conn.scalar(
            STATEMENTS.count_unsettled(project_id, cycle=1, phase=Phase.BUILD, exclude=first["id"])
        )
        depth = (await conn.execute(STATEMENTS.depth(project_id))).mappings().all()
    async with migrated_pool.acquire() as raw:
        asyncpg_row = await raw.fetchrow("SELECT * FROM job WHERE id = $1", first["id"])

    assert again is None
    assert rows.to_record(dict(one)) == rows.to_record(asyncpg_row)
    assert rows.to_record(dict(keyed)).payload == {"subject": "s"}
    assert [row["id"] for row in listed] == [first["id"]]
    assert unsettled == 1
    assert [(str(row["state"]), row["count"]) for row in depth] == [("ready", 2)]
