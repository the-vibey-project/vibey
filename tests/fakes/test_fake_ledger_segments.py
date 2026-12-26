# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What the LedgerSegmentStore contract does not cover about the in-memory fake."""

from uuid import uuid4

import pytest

from tests.fakes.ledger_segments import FaultableLedgerSegmentStore
from vibey.domain.engine.services.ledger_segment import LedgerSegment


async def test_a_failed_put_stores_nothing_and_the_next_put_succeeds() -> None:
    store = FaultableLedgerSegmentStore()
    segment = LedgerSegment.seal(
        project_id=uuid4(), first_seq=1, last_seq=1, codec="jsonl+zlib", data=b"x"
    )
    store.fail_next_put(RuntimeError("store down"))

    with pytest.raises(RuntimeError, match="store down"):
        await store.put_segment(segment)
    assert await store.segments_for_project(segment.project_id) == ()

    await store.put_segment(segment)
    assert await store.segments_for_project(segment.project_id) == (segment,)


def test_no_update_or_delete_is_offered() -> None:
    for name in ("update", "delete", "remove", "clear", "put_raw", "remove_raw"):
        assert not hasattr(FaultableLedgerSegmentStore, name)
