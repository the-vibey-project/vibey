# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory stand-ins for the clients the log transports are handed.

Each factory class is also the client it builds, so a test scripts and reads one object.
"""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from typing import Any

from vibey.infrastructure.bootstrap.repositories.interfaces.blob_container_client_factory_interface import (
    BlobContainerClientFactoryInterface,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.document_client_factory_interface import (
    DocumentClientFactoryInterface,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.event_hub_producer_factory_interface import (
    EventHubProducerFactoryInterface,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.http_session_factory_interface import (
    HttpSessionFactoryInterface,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.kusto_ingest_client_factory_interface import (
    KustoIngestClientFactoryInterface,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.sql_engine_factory_interface import (
    SqlEngineFactoryInterface,
)


class InMemoryEventBatch:
    """Holds events up to `max_size_bytes`; `add` raises `ValueError` past it, as the SDK does."""

    def __init__(self, max_size_bytes: int) -> None:
        self.max_size_bytes = max_size_bytes
        self.events: list[bytes] = []

    def add(self, event: Any) -> None:
        body = b"".join(event.body)
        if sum(map(len, self.events)) + len(body) > self.max_size_bytes:
            raise ValueError("EventDataBatch has reached its size limit")
        self.events.append(body)


class InMemoryEventHub(EventHubProducerFactoryInterface):
    def __init__(
        self,
        *,
        max_size_bytes: int = 1_048_576,
        send_error: Exception | None = None,
        close_error: Exception | None = None,
    ) -> None:
        self.max_size_bytes = max_size_bytes
        self.send_error = send_error
        self.close_error = close_error
        self.created: list[tuple[str, str, Any]] = []
        self.sent: list[list[bytes]] = []
        self.closed = 0

    def create(
        self, fully_qualified_namespace: str, eventhub_name: str, credential: Any
    ) -> InMemoryEventHub:
        self.created.append((fully_qualified_namespace, eventhub_name, credential))
        return self

    def create_batch(self) -> InMemoryEventBatch:
        return InMemoryEventBatch(self.max_size_bytes)

    def send_batch(self, batch: InMemoryEventBatch) -> None:
        if self.send_error is not None:
            raise self.send_error
        self.sent.append(list(batch.events))

    def close(self) -> None:
        self.closed += 1
        if self.close_error is not None:
            raise self.close_error


@dataclass(frozen=True)
class Ingestion:
    database: str
    table: str
    payload: str


class InMemoryKustoIngest(KustoIngestClientFactoryInterface):
    def __init__(self, *, failure: Exception | None = None) -> None:
        self.failure = failure
        self.created: list[tuple[str, Any]] = []
        self.ingestions: list[Ingestion] = []

    def create(self, cluster_uri: str, credential: Any) -> InMemoryKustoIngest:
        self.created.append((cluster_uri, credential))
        return self

    def ingest_from_stream(self, stream: Any, *, ingestion_properties: Any) -> None:
        if self.failure is not None:
            raise self.failure
        self.ingestions.append(
            Ingestion(ingestion_properties.database, ingestion_properties.table, stream.read())
        )


class ResourceExistsError(Exception):
    """What a duplicate create raises; named as the Azure SDK names it."""


class InMemoryBlob:
    def __init__(self, service: InMemoryBlobService, name: str) -> None:
        self._service = service
        self.name = name

    def create_append_blob(self) -> None:
        self._service.check()
        if self.name in self._service.blobs:
            raise ResourceExistsError(self.name)
        self._service.blobs[self.name] = b""

    def append_block(self, data: bytes, *, length: int) -> None:
        self._service.check()
        self._service.appends.append(self.name)
        self._service.blobs[self.name] = self._service.blobs.get(self.name, b"") + data[:length]

    def upload_blob(self, data: bytes, *, overwrite: bool = False) -> None:
        self._service.check()
        if self.name in self._service.blobs and not overwrite:
            raise ResourceExistsError(self.name)
        self._service.uploads.append(self.name)
        self._service.blobs[self.name] = data


class InMemoryBlobService(BlobContainerClientFactoryInterface):
    """The factory and the container client. `failure` is raised by every blob operation."""

    def __init__(
        self, *, failure: Exception | None = None, construction_error: Exception | None = None
    ) -> None:
        self.failure = failure
        self.construction_error = construction_error
        self.created: list[tuple[str, str | None, str | None]] = []
        self.containers: set[str] = set()
        self.blobs: dict[str, bytes] = {}
        self.clients: list[str] = []
        self.appends: list[str] = []
        self.uploads: list[str] = []

    def create(
        self, *, container: str, account_url: str | None, conn_str: str | None
    ) -> InMemoryBlobService:
        if self.construction_error is not None:
            raise self.construction_error
        self.created.append((container, account_url, conn_str))
        return self

    def create_container(self, name: str) -> None:
        if name in self.containers:
            raise ResourceExistsError(name)
        self.containers.add(name)

    def get_blob_client(self, name: str) -> InMemoryBlob:
        self.clients.append(name)
        return InMemoryBlob(self, name)

    def check(self) -> None:
        if self.failure is not None:
            raise self.failure


class InMemoryCollection:
    def __init__(self, store: InMemoryDocumentStore) -> None:
        self._store = store
        self.documents: list[dict[str, Any]] = []
        self.indexes: list[dict[str, Any]] = []

    def insert_many(self, documents: Sequence[dict[str, Any]], *, ordered: bool = True) -> None:
        if self._store.insert_error is not None:
            raise self._store.insert_error
        self.documents.extend(documents)

    def create_index(self, keys: list[tuple[str, int]], **options: Any) -> None:
        self.indexes.append({"keys": keys, **options})
        if self._store.index_error is not None:
            raise self._store.index_error

    def find(self, query: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Equality matching only, which is all the transport's readers need."""
        wanted = (query or {}).items()
        return [d for d in self.documents if all(d.get(k) == v for k, v in wanted)]


class InMemoryDocumentStore(DocumentClientFactoryInterface):
    """The factory and the client; `store[database][collection]` is made on first use."""

    def __init__(
        self,
        *,
        insert_error: Exception | None = None,
        index_error: Exception | None = None,
        close_error: Exception | None = None,
        construction_error: Exception | None = None,
    ) -> None:
        self.insert_error = insert_error
        self.index_error = index_error
        self.close_error = close_error
        self.construction_error = construction_error
        self.created: list[tuple[str, int]] = []
        self.databases: dict[str, dict[str, InMemoryCollection]] = {}
        self.closed = 0
        self.commands: list[str] = []

    def create(self, uri: str, connect_timeout_ms: int) -> InMemoryDocumentStore:
        if self.construction_error is not None:
            raise self.construction_error
        self.created.append((uri, connect_timeout_ms))
        return self

    def __getitem__(self, database: str) -> _InMemoryDatabase:
        return _InMemoryDatabase(self, database)

    def collection(self, database: str, name: str) -> InMemoryCollection:
        names = self.databases.setdefault(database, {})
        return names.setdefault(name, InMemoryCollection(self))

    def close(self) -> None:
        self.closed += 1
        if self.close_error is not None:
            raise self.close_error


class _InMemoryDatabase:
    def command(self, name: str) -> dict[str, int]:
        self._store.commands.append(name)
        return {"ok": 1}

    def __init__(self, store: InMemoryDocumentStore, name: str) -> None:
        self._store = store
        self._name = name

    def __getitem__(self, collection: str) -> InMemoryCollection:
        return self._store.collection(self._name, collection)


@dataclass(frozen=True)
class _Dialect:
    name: str


class InMemorySqlEngine(SqlEngineFactoryInterface):
    """The factory and the engine. It records statements; it does not run them."""

    def __init__(
        self,
        dialect: str = "sqlite",
        *,
        execute_error: Exception | None = None,
        dispose_error: Exception | None = None,
        construction_error: Exception | None = None,
    ) -> None:
        self.dialect = _Dialect(dialect)
        self.execute_error = execute_error
        self.dispose_error = dispose_error
        self.construction_error = construction_error
        self.created: list[tuple[str, dict[str, Any]]] = []
        self.executed: list[tuple[str, Any]] = []
        self.disposed = 0

    def create(self, dsn: str, **kwargs: Any) -> InMemorySqlEngine:
        if self.construction_error is not None:
            raise self.construction_error
        self.created.append((dsn, kwargs))
        return self

    def begin(self) -> AbstractContextManager[InMemorySqlEngine]:
        return nullcontext(self)

    def execute(self, statement: Any, parameters: Any = None) -> None:
        if self.execute_error is not None:
            raise self.execute_error
        self.executed.append((str(statement), parameters))

    def dispose(self) -> None:
        self.disposed += 1
        if self.dispose_error is not None:
            raise self.dispose_error


@dataclass(frozen=True)
class Post:
    url: str
    data: bytes
    headers: dict[str, str]
    timeout: float | None


class HttpAnswer:
    def __init__(self, status_code: int, body: dict[str, Any]) -> None:
        self.status_code = status_code
        self._body = body

    def json(self) -> dict[str, Any]:
        return self._body


class RecordingHttpSession(HttpSessionFactoryInterface):
    """The factory and the session. Every post is recorded and answered with `status_code`."""

    def __init__(
        self,
        status_code: int = 200,
        *,
        body: dict[str, Any] | None = None,
        post_error: Exception | None = None,
        close_error: Exception | None = None,
        construction_error: Exception | None = None,
    ) -> None:
        self.status_code = status_code
        self.body = body or {}
        self.post_error = post_error
        self.close_error = close_error
        self.construction_error = construction_error
        self.posts: list[Post] = []
        self.closed = 0

    def create(self) -> RecordingHttpSession:
        if self.construction_error is not None:
            raise self.construction_error
        return self

    def post(
        self,
        url: str,
        data: bytes = b"",
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
    ) -> HttpAnswer:
        if self.post_error is not None:
            raise self.post_error
        self.posts.append(Post(url, data, dict(headers or {}), timeout))
        return HttpAnswer(self.status_code, self.body)

    def close(self) -> None:
        self.closed += 1
        if self.close_error is not None:
            raise self.close_error
