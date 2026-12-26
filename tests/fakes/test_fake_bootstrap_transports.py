# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The transport fakes keep the rules the real clients would hold a caller to."""

from __future__ import annotations

import pytest

from tests.fakes.bootstrap_transports import (
    InMemoryBlobService,
    InMemoryDocumentStore,
    InMemoryEventBatch,
    ResourceExistsError,
)


def test_blob_service_duplicate_container_raises() -> None:
    service = InMemoryBlobService()
    service.create_container("logs")
    with pytest.raises(ResourceExistsError):
        service.create_container("logs")


def test_blob_service_refuses_to_overwrite_a_blob() -> None:
    blob = InMemoryBlobService().get_blob_client("a")
    blob.upload_blob(b"one")
    with pytest.raises(ResourceExistsError):
        blob.upload_blob(b"two")
    with pytest.raises(ResourceExistsError):
        blob.create_append_blob()


def test_event_hub_enforces_batch_limit() -> None:
    from azure.eventhub import EventData

    batch = InMemoryEventBatch(max_size_bytes=5)
    batch.add(EventData(b"abc"))
    with pytest.raises(ValueError, match="size limit"):
        batch.add(EventData(b"def"))
    assert batch.events == [b"abc"]


def test_document_store_finds_what_was_inserted() -> None:
    collection = InMemoryDocumentStore()["db"]["logs"]
    collection.insert_many([{"m": 1}, {"m": 2}])
    assert collection.find({"m": 2}) == [{"m": 2}]
    assert len(collection.find()) == 2
