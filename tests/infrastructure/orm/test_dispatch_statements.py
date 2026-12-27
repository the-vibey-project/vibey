# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The dispatch statements and the outbox writer, with no database."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy.dialects.postgresql import asyncpg as asyncpg_dialect

from tests.fakes.orm import FakeConnection, FakeResult
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.infrastructure.engine.repositories.dispatch_outbox_writer import DispatchOutboxWriter
from vibey.infrastructure.engine.repositories.dispatch_statements import DispatchStatements
from vibey.infrastructure.engine.repositories.interfaces.dispatch_outbox_writer_interface import (
    DispatchOutboxWriterInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.dispatch_statements_interface import (
    DispatchStatementsInterface,
)


def _sql(statement: object) -> str:
    return str(statement.compile(dialect=asyncpg_dialect.dialect()))  # type: ignore[attr-defined]


def _dispatch() -> JobDispatch:
    return JobDispatch(uuid4(), uuid4(), 2, "build.implement", datetime.now(UTC))


def test_release_enqueued_only_moves_sequence_zero_to_one() -> None:
    compiled = (
        DispatchStatements().release_enqueued(uuid4()).compile(dialect=asyncpg_dialect.dialect())
    )

    assert "job.dispatch_seq = " in str(compiled)
    assert compiled.params["dispatch_seq"] == 1
    assert compiled.params["dispatch_seq_1"] == 0


def test_release_dependents_names_the_acked_job_and_checks_every_dependency() -> None:
    acked = uuid4()
    compiled = (
        DispatchStatements().release_dependents(acked).compile(dialect=asyncpg_dialect.dialect())
    )

    assert acked in compiled.params.values()
    assert str(compiled).count("EXISTS (SELECT") == 2


async def test_the_writer_keys_by_job_and_generation() -> None:
    conn = FakeConnection([FakeResult(rowcount=1)])
    dispatch = _dispatch()

    assert await DispatchOutboxWriter().write(conn, dispatch) is True  # type: ignore[arg-type]

    values = conn.statements[0].compile(dialect=asyncpg_dialect.dialect()).params  # type: ignore[attr-defined]
    assert values["idempotency_key"] == f"dispatch:{dispatch.job_id}:2"
    assert values["payload"]["dispatch_seq"] == 2


async def test_the_writer_reports_a_duplicate() -> None:
    conn = FakeConnection([FakeResult(rowcount=0)])

    assert await DispatchOutboxWriter().write(conn, _dispatch()) is False  # type: ignore[arg-type]


def test_the_statements_and_the_writer_are_their_declared_seams() -> None:
    assert isinstance(DispatchStatements(), DispatchStatementsInterface)
    assert isinstance(DispatchOutboxWriter(), DispatchOutboxWriterInterface)
    assert "RETURNING job.id" in _sql(DispatchStatements().release_enqueued(uuid4()))


def test_the_dispatched_claim_is_fenced_by_job_generation_and_project() -> None:
    dispatch = _dispatch()
    compiled = (
        DispatchStatements()
        .claim_dispatched(dispatch, owner="w", lease=timedelta(seconds=30))
        .compile(dialect=asyncpg_dialect.dialect())
    )

    where = str(compiled).split("WHERE", 1)[1]
    assert "job.id = " in where and "job.project_id = " in where
    assert "job.dispatch_seq = " in where
    assert dispatch.job_id in compiled.params.values()


def test_the_dispatched_claim_takes_over_only_an_expired_lease() -> None:
    sql = _sql(
        DispatchStatements().claim_dispatched(_dispatch(), owner="w", lease=timedelta(seconds=30))
    )

    assert "job.lease_expires_at < now()" in sql


def test_the_snapshot_computes_deps_met() -> None:
    assert "AS deps_met" in _sql(DispatchStatements().snapshot(uuid4()))


def test_mark_dispatched_names_the_generation() -> None:
    compiled = (
        DispatchStatements().mark_dispatched(uuid4(), 3).compile(dialect=asyncpg_dialect.dialect())
    )

    assert "job.dispatch_seq = " in str(compiled)
    assert 3 in compiled.params.values()


def test_nack_redispatch_bumps_below_the_bound_and_clears_the_stamp() -> None:
    statement = DispatchStatements().nack_redispatch(uuid4(), owner="w", error={"r": "x"})
    compiled = statement.compile(dialect=asyncpg_dialect.dialect())
    sql = str(compiled)

    assert "THEN job.dispatch_seq ELSE job.dispatch_seq +" in sql
    assert "job.lease_owner =" in sql
    assert "CASE WHEN (job.attempts >= job.max_attempts)" in sql
    assert "least(" in sql and "power(" in sql and "random()" in sql
    assert compiled.params["dispatched_at"] is None
    # The queue's own `RETURNING` of the whole row: the dispatch and the ledger read it.
    assert "RETURNING job.id, job.project_id, " in sql and "job.dispatch_seq" in sql


def test_defer_redispatch_always_bumps() -> None:
    retry_at = datetime.now(UTC)
    statement = DispatchStatements().defer_redispatch(
        uuid4(), owner="w", retry_at=retry_at, error={"r": "x"}
    )
    compiled = statement.compile(dialect=asyncpg_dialect.dialect())
    sql = str(compiled)

    assert "dispatch_seq=(job.dispatch_seq +" in sql
    assert "job.lease_owner =" in sql and "job.state =" in sql
    assert retry_at in compiled.params.values()
    assert "RETURNING job.id, job.project_id, " in sql and "job.dispatch_seq" in sql
