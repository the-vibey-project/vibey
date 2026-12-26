# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The job queue's enqueue-side statements, as SQLAlchemy Core (#592; no database)."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy.dialects.postgresql.asyncpg import dialect

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.interfaces.job_statements_interface import (
    JobStatementsInterface,
)
from vibey.infrastructure.engine.repositories.job_row_mapper import JobRowMapper
from vibey.infrastructure.engine.repositories.job_statements import JobStatements

STATEMENTS = JobStatements()


def compiled(statement: object) -> tuple[str, list[object]]:
    built = statement.compile(dialect=dialect())  # type: ignore[attr-defined]
    return " ".join(str(built).split()), list(built.params.values())


def request() -> EnqueueRequest:
    return EnqueueRequest(
        project_id=uuid4(), cycle=1, phase=Phase.BUILD, kind="build.implement", idempotency_key="k"
    )


def test_the_statements_are_declared() -> None:
    assert isinstance(STATEMENTS, JobStatementsInterface)


def test_the_insert_does_nothing_on_a_repeated_key_and_returns_the_row() -> None:
    text, _ = compiled(STATEMENTS.insert_job(request()))

    assert "ON CONFLICT (project_id, idempotency_key) DO NOTHING RETURNING" in text
    assert "coalesce(" in text and "now()" in text


def test_a_dependency_is_recorded_once() -> None:
    text, values = compiled(STATEMENTS.insert_dependency(job := uuid4(), parent := uuid4()))

    assert "ON CONFLICT DO NOTHING" in text
    assert {job, parent} <= set(values)


def test_the_notification_binds_its_channel_and_project() -> None:
    project = uuid4()

    text, values = compiled(STATEMENTS.notify_ready(project))

    assert "pg_notify(" in text
    assert str(project) not in text
    assert values == ["vibey_job_ready", str(project)]


def test_the_key_lookups_read_the_row_and_its_id() -> None:
    project = uuid4()

    whole, whole_values = compiled(STATEMENTS.by_key(project, "k"))
    only_id, _ = compiled(STATEMENTS.id_by_key(project, "k"))

    assert "job.idempotency_key =" in whole and whole_values == [project, "k"]
    assert only_id.startswith("SELECT job.id FROM job")


def test_a_cycle_is_listed_oldest_first() -> None:
    text, _ = compiled(STATEMENTS.list_for_cycle(uuid4(), cycle=1, kind="build.implement"))

    assert text.endswith("ORDER BY job.created_at ASC, job.id ASC")


def test_the_unsettled_count_excludes_a_job_only_when_asked() -> None:
    every, _ = compiled(
        STATEMENTS.count_unsettled(uuid4(), cycle=1, phase=Phase.BUILD, exclude=None)
    )
    others, _ = compiled(
        STATEMENTS.count_unsettled(uuid4(), cycle=1, phase=Phase.BUILD, exclude=uuid4())
    )

    assert "job.id !=" not in every
    assert "job.id !=" in others
    assert "NOT IN" in every


def test_the_depth_counts_by_state_and_get_reads_one_job() -> None:
    depth, _ = compiled(STATEMENTS.depth(uuid4()))
    one, _ = compiled(STATEMENTS.get(uuid4()))

    assert depth.endswith("GROUP BY job.state")
    assert "WHERE job.id =" in one


def test_the_row_mapper_reads_text_and_decoded_json_the_same() -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC)
    row: dict[str, object] = {
        "id": uuid4(),
        "project_id": uuid4(),
        "cycle": 1,
        "phase": "build",
        "kind": "build.implement",
        "state": "ready",
        "priority": 0,
        "work_item_id": None,
        "payload": {"a": 1},
        "requirement": {},
        "idempotency_key": "k",
        "attempts": 0,
        "max_attempts": 7,
        "run_after": now,
        "lease_owner": None,
        "lease_expires_at": None,
        "assigned_engine": None,
        "last_error": {"e": "x"},
        "created_at": now,
        "updated_at": now,
        "bump_seq": None,
        "bump_named": False,
    }
    mapper = JobRowMapper(lenient=False)
    text_row = {**row, "payload": '{"a": 1}', "requirement": "{}", "last_error": '{"e": "x"}'}

    assert mapper.to_record(row) == mapper.to_record(text_row)
