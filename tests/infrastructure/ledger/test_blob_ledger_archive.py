# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The archive tier on the blob surface (vibey#114): stored once, read back, walked."""

import json

import pytest

from tests.infrastructure.orm.test_tiered_event_merger import CODEC, PROJECT, _event
from vibey.domain.engine.models.ledger_archive_error import LedgerArchiveError
from vibey.domain.engine.models.segment_walk_finding_kind import SegmentWalkFindingKind as Kind
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.domain.engine.services.ledger_chain import LedgerChain
from vibey.domain.engine.services.ledger_segment import LedgerSegment
from vibey.domain.engine.services.segment_hash_walk import SegmentHashWalk
from vibey.infrastructure.engine.repositories.blob_ledger_archive import BlobLedgerArchive
from vibey.infrastructure.engine.repositories.interfaces.blob_ledger_archive_interface import (
    BlobLedgerArchiveInterface,
)
from vibey.infrastructure.engine.services.in_memory_blob import InMemoryBlob
from vibey.infrastructure.engine.services.segment_deep_verifier import SegmentDeepVerifier

BUCKET = "b"
EVENTS = tuple(_event(seq) for seq in range(1, 5))
HEAD = f"{PROJECT}/head.json"
FIRST_ENTRY = f"{PROJECT}/segments/{1:020d}.json"


def _segments() -> tuple[LedgerSegmentInterface, ...]:
    first = CODEC.seal(PROJECT, EVENTS[:2])
    assert first.manifest is not None
    return first, CODEC.seal(PROJECT, EVENTS[2:], prev_link=first.manifest.end_link)


async def _stored() -> tuple[InMemoryBlob, BlobLedgerArchive]:
    blob = InMemoryBlob()
    archive = BlobLedgerArchive(blob)
    await archive.put(BUCKET, PROJECT, _segments())
    return blob, archive


async def test_segments_are_stored_once_and_read_back_bit_for_bit() -> None:
    blob = InMemoryBlob()
    archive = BlobLedgerArchive(blob)

    assert isinstance(archive, BlobLedgerArchiveInterface)
    assert await archive.archived_through(BUCKET, PROJECT) == 0
    assert await archive.put(BUCKET, PROJECT, _segments()[:1]) == 1
    assert await archive.put(BUCKET, PROJECT, _segments()) == 1
    held = dict(blob.objects)
    assert await archive.put(BUCKET, PROJECT, _segments()) == 0
    # An older, shorter run never moves the head back.
    assert await archive.put(BUCKET, PROJECT, _segments()[:1]) == 0
    assert await archive.put(BUCKET, PROJECT, ()) == 0
    assert blob.objects == held

    contents = await archive.read(BUCKET, PROJECT)

    assert contents.segments == _segments() and not contents.findings
    assert contents.last_seq == 4 == await archive.archived_through(BUCKET, PROJECT)
    assert SegmentHashWalk().walk(PROJECT, contents.segments).ok


async def test_an_empty_archive_reads_as_nothing() -> None:
    contents = await BlobLedgerArchive(InMemoryBlob()).read(BUCKET, PROJECT)

    assert contents.segments == () and contents.findings == () and contents.last_seq == 0


async def test_an_object_holding_other_bytes_is_never_replaced() -> None:
    blob, archive = await _stored()
    blob.objects[(BUCKET, FIRST_ENTRY)] = b"other"

    with pytest.raises(LedgerArchiveError, match="never replaced"):
        await archive.put(BUCKET, PROJECT, _segments())

    assert blob.objects[(BUCKET, FIRST_ENTRY)] == b"other"


async def test_a_write_that_does_not_read_back_is_an_error() -> None:
    class Corrupting(InMemoryBlob):
        async def put_blob(
            self, bucket: str, key: str, content: bytes, content_type: str | None = None
        ) -> str:
            return await super().put_blob(bucket, key, content[:-1], content_type)

    with pytest.raises(LedgerArchiveError, match="did not read back"):
        await BlobLedgerArchive(Corrupting()).put(BUCKET, PROJECT, _segments())


def _entry(blob: InMemoryBlob, **changes: object) -> None:
    fields = json.loads(blob.objects[(BUCKET, FIRST_ENTRY)]) | changes
    blob.objects[(BUCKET, FIRST_ENTRY)] = json.dumps(fields).encode()


@pytest.mark.parametrize(
    ("changes", "detail"),
    [
        ({"format": "other"}, "unreadable"),
        ({"last_seq": 0}, "unreadable"),
        ({"manifest": {}}, "unreadable"),
        ({"digest": "0" * 64}, "names data that is not stored"),
    ],
)
async def test_a_damaged_entry_is_a_finding(changes: dict[str, object], detail: str) -> None:
    blob, archive = await _stored()
    _entry(blob, **changes)

    contents = await archive.read(BUCKET, PROJECT)

    assert contents.segments == ()
    assert [f.kind for f in contents.findings] == [Kind.ARCHIVE_ENTRY]
    assert detail in contents.findings[0].detail


async def test_an_entry_without_a_manifest_reads_and_fails_the_walk() -> None:
    blob, archive = await _stored()
    _entry(blob, manifest=None)

    contents = await archive.read(BUCKET, PROJECT)

    assert not SegmentHashWalk().walk(PROJECT, contents.segments).ok


async def test_a_lost_entry_is_not_mistaken_for_the_end() -> None:
    blob, archive = await _stored()
    del blob.objects[(BUCKET, f"{PROJECT}/segments/{3:020d}.json")]

    contents = await archive.read(BUCKET, PROJECT)

    assert contents.last_seq == 2
    assert "the head names seq 4" in contents.findings[0].detail


async def test_an_unreadable_head_is_a_finding() -> None:
    blob, archive = await _stored()
    blob.objects[(BUCKET, HEAD)] = b"{}"

    contents = await archive.read(BUCKET, PROJECT)

    assert "head" in contents.findings[0].detail
    with pytest.raises(LedgerArchiveError):
        await archive.archived_through(BUCKET, PROJECT)


async def test_changed_data_fails_the_hash_walk_without_decompressing() -> None:
    blob, archive = await _stored()
    blob.objects[(BUCKET, f"{PROJECT}/data/{_segments()[0].digest}")] = b"rot"

    contents = await archive.read(BUCKET, PROJECT)
    walk = SegmentHashWalk().walk(PROJECT, contents.segments)

    assert [f.kind for f in walk.findings] == [Kind.STORED_BYTES]


def test_a_deep_verify_checks_the_records_against_the_manifest() -> None:
    verifier = SegmentDeepVerifier()
    first, second = _segments()

    events, findings = verifier.verify(PROJECT, first)
    assert events == EVENTS[:2] and not findings

    rotten = LedgerSegment.seal(
        project_id=PROJECT, first_seq=1, last_seq=2, codec=first.codec, data=b"rot"
    )
    assert verifier.verify(PROJECT, rotten)[0] == ()
    assert verifier.verify(PROJECT, rotten)[1][0].kind is Kind.RECORDS

    bare = CODEC.seal(PROJECT, EVENTS[2:])
    assert "no manifest" in verifier.verify(PROJECT, bare)[1][0].detail

    # A manifest that claims other records than the bytes hold.
    assert first.manifest is not None and second.manifest is not None
    lying = LedgerSegment.seal(
        project_id=PROJECT,
        first_seq=1,
        last_seq=2,
        codec=first.codec,
        data=first.data,
        manifest=second.manifest,
    )
    details = " ".join(f.detail for f in verifier.verify(PROJECT, lying)[1])
    assert "plaintext digest" in details and "record digests differ" in details
    assert LedgerChain().genesis(PROJECT) == first.manifest.prev_link
