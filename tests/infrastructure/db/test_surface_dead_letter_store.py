# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The dead-letter store against PostgreSQL, as the application role."""

from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.infrastructure.engine.models.surface_dead_letter_entry import SurfaceDeadLetterEntry
from vibey.infrastructure.engine.repositories.postgres_surface_dead_letter_repository import (
    PostgresSurfaceDeadLetterRepository,
)

_AT = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)


def _entry(dedupe_key: str, *, at: datetime = _AT) -> SurfaceDeadLetterEntry:
    return SurfaceDeadLetterEntry(
        surface="tracker",
        operation="create_ticket",
        op_id="op-1",
        request_id="req-1",
        dedupe_key=dedupe_key,
        reason="failed",
        detail="boom",
        attempts=3,
        delivery_count=1,
        instance="lane-a",
        dead_lettered_at=at,
        request={"title": "t", "labels": ["a"]},
        retained=True,
    )


async def test_a_dead_letter_is_written_once(migrated_pool: MigratedDatabase) -> None:
    store = PostgresSurfaceDeadLetterRepository(migrated_pool)

    assert await store.record(_entry("once")) is True
    assert await store.record(_entry("once")) is False

    (only,) = await store.recent()
    written = asdict(_entry("once"))
    assert {name: getattr(only, name) for name in written} == written
    assert only.answered_at is None
    assert await store.get(only.id) == only
    assert await store.get(uuid4()) is None


async def test_answering_is_once_and_never_rewrites_the_evidence(
    migrated_pool: MigratedDatabase,
) -> None:
    store = PostgresSurfaceDeadLetterRepository(migrated_pool)
    await store.record(_entry("answer"))
    (before,) = await store.recent()

    assert await store.mark_answered(
        before.id, answered_by="adam", requeue_request_id="req-2", at=_AT
    )
    assert not await store.mark_answered(
        before.id, answered_by="other", requeue_request_id=None, at=_AT
    )

    after = await store.get(before.id)
    assert after is not None
    assert (after.answered_by, after.requeue_request_id, after.answered_at) == (
        "adam",
        "req-2",
        _AT,
    )
    evidence = asdict(_entry("answer"))
    assert {name: getattr(after, name) for name in evidence} == evidence
    assert after.recorded_at == before.recorded_at


async def test_recent_hides_answered_rows_by_default(migrated_pool: MigratedDatabase) -> None:
    store = PostgresSurfaceDeadLetterRepository(migrated_pool)
    await store.record(_entry("older", at=_AT - timedelta(hours=1)))
    await store.record(_entry("newer"))
    newest, oldest = await store.recent()
    assert (newest.dedupe_key, oldest.dedupe_key) == ("newer", "older")

    await store.mark_answered(newest.id, answered_by="adam", requeue_request_id=None, at=_AT)

    assert [row.dedupe_key for row in await store.recent()] == ["older"]
    assert [row.dedupe_key for row in await store.recent(include_answered=True)] == [
        "newer",
        "older",
    ]
    assert [row.dedupe_key for row in await store.recent(limit=1)] == ["older"]
    assert await store.recent(surface="docs") == ()
