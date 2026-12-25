# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The storage ports, served by their surface lanes (draft ADR-0047 §2)."""

from __future__ import annotations

import pytest

from tests.fakes.surface_lanes import RecordingSurfaceLaneClient
from vibey.application.engine.services.interfaces.blob_port_interface import BlobPortInterface
from vibey.application.engine.services.interfaces.cache_port_interface import CachePortInterface
from vibey.application.engine.services.interfaces.files_port_interface import FilesPortInterface
from vibey.application.engine.services.interfaces.secrets_port_interface import (
    SecretsPortInterface,
)
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surface_payload_too_large import SurfacePayloadTooLarge
from vibey.domain.engine.services.surface_args_codec import SurfaceArgsCodec
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.infrastructure.engine.services.queued_blob import QueuedBlob
from vibey.infrastructure.engine.services.queued_cache import QueuedCache
from vibey.infrastructure.engine.services.queued_files import QueuedFiles
from vibey.infrastructure.engine.services.queued_secrets import QueuedSecrets

SECRETS, FILES = SurfaceName.SECRETS, SurfaceName.FILES
BLOB, CACHE = SurfaceName.BLOB, SurfaceName.CACHE

CALLS = [
    (QueuedSecrets, "get_secret", ("k",), SECRETS, {"key": "k"}, "v"),
    (QueuedSecrets, "set_secret", ("k", "v"), SECRETS, {"key": "k", "value": "v"}, None),
    (
        QueuedFiles,
        "upload_file",
        ("a/b", b"x"),
        FILES,
        {"remote_path": "a/b", "content": b"x"},
        "u",
    ),
    (QueuedFiles, "download_file", ("a/b",), FILES, {"remote_path": "a/b"}, b"x"),
    (
        QueuedBlob,
        "put_blob",
        ("bk", "k", b"x"),
        BLOB,
        {"bucket": "bk", "key": "k", "content": b"x", "content_type": None},
        "s3://bk/k",
    ),
    (
        QueuedBlob,
        "put_blob",
        ("bk", "k", b"x", "text/plain"),
        BLOB,
        {"bucket": "bk", "key": "k", "content": b"x", "content_type": "text/plain"},
        "s3://bk/k",
    ),
    (QueuedBlob, "get_blob", ("bk", "k"), BLOB, {"bucket": "bk", "key": "k"}, b"x"),
    (QueuedCache, "get", ("k",), CACHE, {"key": "k"}, "v"),
    (QueuedCache, "set", ("k", "v"), CACHE, {"key": "k", "value": "v", "ttl_seconds": None}, None),
    (QueuedCache, "set", ("k", "v", 5), CACHE, {"key": "k", "value": "v", "ttl_seconds": 5}, None),
    (QueuedCache, "delete", ("k",), CACHE, {"key": "k"}, None),
]


@pytest.mark.parametrize(("port", "method", "given", "surface", "arguments", "answer"), CALLS)
async def test_each_method_is_one_lane_call(
    port: type,
    method: str,
    given: tuple[object, ...],
    surface: SurfaceName,
    arguments: dict[str, object],
    answer: object,
) -> None:
    client = RecordingSurfaceLaneClient()
    client.script[(surface, method)] = [answer]

    result = await getattr(port(client), method)(*given)

    assert result == answer
    assert client.calls == [(surface, method, arguments, None)]


@pytest.mark.parametrize(("port", "method", "given", "surface", "arguments", "answer"), CALLS)
def test_the_mapping_is_one_the_lane_accepts(
    port: type,
    method: str,
    given: tuple[object, ...],
    surface: SurfaceName,
    arguments: dict[str, object],
    answer: object,
) -> None:
    # The recording client takes any names; the catalogue is what a real lane holds.
    spec = SurfaceCatalogue().get(surface, method)

    wire = SurfaceArgsCodec().to_wire(spec, arguments)

    assert set(wire) == set(arguments)


async def test_a_cache_miss_is_none() -> None:
    client = RecordingSurfaceLaneClient()
    client.script[(CACHE, "get")] = [None]

    assert await QueuedCache(client).get("absent") is None


@pytest.mark.parametrize(
    ("port", "method", "given", "surface", "expected"),
    [
        (QueuedSecrets, "get_secret", ("k",), SECRETS, "str"),
        (QueuedFiles, "upload_file", ("a", b"x"), FILES, "str"),
        (QueuedFiles, "download_file", ("a",), FILES, "bytes"),
        (QueuedBlob, "put_blob", ("bk", "k", b"x"), BLOB, "str"),
        (QueuedBlob, "get_blob", ("bk", "k"), BLOB, "bytes"),
        (QueuedCache, "get", ("k",), CACHE, "str | None"),
    ],
)
async def test_a_wrongly_typed_answer_is_an_error(
    port: type, method: str, given: tuple[object, ...], surface: SurfaceName, expected: str
) -> None:
    client = RecordingSurfaceLaneClient()
    client.script[(surface, method)] = [42]

    with pytest.raises(RuntimeError) as refused:
        await getattr(port(client), method)(*given)

    assert str(refused.value) == f"{surface.value}.{method} answered int, not {expected}"


@pytest.mark.parametrize(
    "error", [FileNotFoundError("a"), SurfacePayloadTooLarge("files", "download_file", 2, 1)]
)
async def test_lane_errors_propagate_unchanged(error: Exception) -> None:
    client = RecordingSurfaceLaneClient()
    client.script[(FILES, "download_file")] = [error]

    with pytest.raises(type(error)) as raised:
        await QueuedFiles(client).download_file("a")

    assert raised.value is error


def test_queued_stores_satisfy_their_ports() -> None:
    client = RecordingSurfaceLaneClient()
    secrets: SecretsPortInterface = QueuedSecrets(client)
    files: FilesPortInterface = QueuedFiles(client)
    blob: BlobPortInterface = QueuedBlob(client)
    cache: CachePortInterface = QueuedCache(client)

    assert isinstance(secrets, SecretsPortInterface)
    assert isinstance(files, FilesPortInterface)
    assert isinstance(blob, BlobPortInterface)
    assert isinstance(cache, CachePortInterface)
