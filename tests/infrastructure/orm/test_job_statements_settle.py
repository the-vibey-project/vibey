# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The claim and settle statements as SQLAlchemy Core (#593; no database)."""

from datetime import timedelta
from uuid import uuid4

from sqlalchemy.dialects.postgresql.asyncpg import dialect

from vibey.infrastructure.engine.repositories.job_statements import JobStatements

STATEMENTS = JobStatements()


def compiled(statement: object) -> str:
    return " ".join(str(statement.compile(dialect=dialect())).split())  # type: ignore[attr-defined]


def test_the_claim_locks_one_row_skipping_locked_ones_in_the_queue_order() -> None:
    text = compiled(STATEMENTS.claim(uuid4(), owner="w", lease=timedelta(seconds=30)))

    assert "FOR UPDATE SKIP LOCKED" in text
    order = text[text.index("ORDER BY") :]
    assert order.startswith("ORDER BY j.bump_seq ASC NULLS LAST, j.priority DESC, CASE WHEN")
    assert "END, j.run_after ASC, j.id ASC" in order
    assert "CAST(j.phase AS TEXT) IN" in text


def test_nack_types_its_two_states_as_the_column_does() -> None:
    text = compiled(STATEMENTS.nack(uuid4(), owner="w", error={}))

    branches = text[text.index("CASE") : text.index("END")]

    assert branches.count("::job_state") == 2 and "::VARCHAR" not in branches


def test_recover_narrows_to_a_project_only_when_given_one() -> None:
    every = compiled(STATEMENTS.recover_leased(None))
    one = compiled(STATEMENTS.recover_leased(uuid4()))

    assert "job.project_id =" not in every and "job.project_id =" in one


def test_the_leased_count_narrows_to_a_project_only_when_given_one() -> None:
    every = compiled(STATEMENTS.count_leased(None))
    one = compiled(STATEMENTS.count_leased(uuid4()))

    assert "job.project_id =" not in every and "job.project_id =" in one
