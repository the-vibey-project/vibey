# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The vibey media protocol over HTTP, against a scripted transport (no network)."""

import io
import json
from collections.abc import Mapping

import pytest

from vibey.application.engine.models.media_provider_error import MediaProviderError
from vibey.application.engine.models.media_provider_unavailable import MediaProviderUnavailable
from vibey.domain.engine.models.media_job import MediaJob
from vibey.domain.engine.models.media_job_state import MediaJobState
from vibey.domain.engine.models.media_modality import MediaModality
from vibey.domain.engine.models.moderation_verdict import ModerationVerdict
from vibey.domain.engine.services.media_config import MediaConfig
from vibey.domain.engine.services.media_generation_request import MediaGenerationRequest
from vibey.infrastructure.engine.contracts.transport_response import TransportResponse
from vibey.infrastructure.engine.models.media_transport_error import MediaTransportError
from vibey.infrastructure.engine.services.http_media_provider import HttpMediaProvider
from vibey.infrastructure.engine.services.urllib_media_transport import UrllibMediaTransport

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


class ScriptedTransport:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []
        self.responses: list[TransportResponse | Exception] = []

    async def request(  # type: ignore[no-untyped-def]
        self, method, url, *, headers, body, timeout, max_bytes
    ):
        self.calls.append(
            {"method": method, "url": url, "headers": dict(headers), "body": body, "max": max_bytes}
        )
        nxt = self.responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


def _json(status: int = 200, **body: object) -> TransportResponse:
    return TransportResponse(status, json.dumps(body).encode())


def _provider(
    transport: ScriptedTransport, env: Mapping[str, str] | None = None, **table: object
) -> HttpMediaProvider:
    body = {"url": "http://127.0.0.1:9000", "formats": None}
    body.pop("formats")
    body.update(table)
    config = MediaConfig.from_data({"media": {"providers": {"m": body}}}).providers["m"]
    return HttpMediaProvider(config, transport=transport, environ=(env or {}).get)


REQUEST = MediaGenerationRequest("home.hero", MediaModality.IMAGE, "a red door", "png", ("abc",))


async def test_the_descriptor_mirrors_the_declaration() -> None:
    provider = _provider(
        ScriptedTransport(),
        modalities=["image", "audio"],
        output_formats=["png", "mp3"],
        reference_input_limit=3,
        region="lan",
        long_running=False,
    )
    descriptor = provider.descriptor
    assert (
        descriptor.provider_id == "m" and not descriptor.external and not descriptor.declared_paid
    )
    assert descriptor.modalities == frozenset({MediaModality.IMAGE, MediaModality.AUDIO})
    assert descriptor.output_formats == frozenset({"png", "mp3"})
    assert (descriptor.reference_input_limit, descriptor.region, descriptor.long_running) == (
        3,
        "lan",
        False,
    )


async def test_health_decides_availability_and_never_raises() -> None:
    transport = ScriptedTransport()
    provider = _provider(transport)
    transport.responses = [
        TransportResponse(200, b"{}"),
        TransportResponse(204, b""),
        TransportResponse(503, b""),
        TransportResponse(404, b""),
        MediaTransportError("refused"),
    ]
    assert [await provider.is_available() for _ in range(5)] == [True, False, False, False, False]
    assert transport.calls[0]["url"] == "http://127.0.0.1:9000/v1/health"


async def test_estimate_is_the_declared_cost_not_the_servers_word() -> None:
    provider = _provider(
        ScriptedTransport(),
        url="https://h.example.test",
        external=True,
        declared_paid=True,
        cost_per_unit=0.3,
    )
    assert (await provider.estimate_cost(REQUEST)).amount == 0.3
    assert (await _provider(ScriptedTransport()).estimate_cost(REQUEST)).is_free


async def test_generate_sends_the_idempotency_key_and_the_request() -> None:
    transport = ScriptedTransport()
    transport.responses = [_json(operation_id="op-1", state="running", output_format="png")]
    job = await _provider(transport).generate(REQUEST, idempotency_key="key-1")
    assert (job.operation_id, job.state, job.asset_id, job.output_format) == (
        "op-1",
        MediaJobState.RUNNING,
        "home.hero",
        "png",
    )
    call = transport.calls[0]
    assert call["method"] == "POST" and call["url"].endswith("/v1/generate")  # type: ignore[union-attr]
    assert call["headers"]["Idempotency-Key"] == "key-1"  # type: ignore[index]
    assert call["headers"]["Content-Type"] == "application/json"  # type: ignore[index]
    sent = json.loads(call["body"])  # type: ignore[arg-type]
    assert sent == {
        "modality": "image",
        "prompt": "a red door",
        "output_format": "png",
        "reference_digests": ["abc"],
    }


async def test_poll_and_download_round_trip() -> None:
    transport = ScriptedTransport()
    provider = _provider(transport)
    job = MediaJob("m", "op-1", MediaJobState.RUNNING, asset_id="home.hero")
    transport.responses = [
        _json(state="succeeded", detail="done", output_format="png"),
        TransportResponse(200, PNG),
    ]
    polled = await provider.poll_or_resume(job)
    assert polled.state is MediaJobState.SUCCEEDED and polled.detail == "done"
    artifact = await provider.download(polled)
    assert artifact.content == PNG and artifact.output_format == "png"
    assert transport.calls[1]["url"].endswith("/v1/operations/op-1/artifact")  # type: ignore[union-attr]
    assert (await provider.moderate(artifact)).verdict is ModerationVerdict.ALLOWED


async def test_download_falls_back_to_a_declared_format() -> None:
    transport = ScriptedTransport()
    transport.responses = [TransportResponse(200, PNG)]
    artifact = await _provider(transport).download(
        MediaJob("m", "op", MediaJobState.SUCCEEDED, asset_id="a")
    )
    assert artifact.output_format == "png"


async def test_the_token_comes_from_the_environment_and_only_the_header() -> None:
    transport = ScriptedTransport()
    transport.responses = [TransportResponse(200, b"{}")]
    provider = _provider(
        transport, env={"VIBEY_MEDIA_M_TOKEN": "s3cret"}, token_env="VIBEY_MEDIA_M_TOKEN"
    )
    assert await provider.is_available()
    assert transport.calls[0]["headers"]["Authorization"] == "Bearer s3cret"  # type: ignore[index]


async def test_an_unset_token_is_a_refusal_that_does_not_echo_anything() -> None:
    transport = ScriptedTransport()
    provider = _provider(transport, token_env="VIBEY_MEDIA_M_TOKEN")
    with pytest.raises(MediaProviderError, match="VIBEY_MEDIA_M_TOKEN is not set"):
        await provider.generate(REQUEST, idempotency_key="k")
    assert transport.calls == []


@pytest.mark.parametrize("status", [408, 425, 429, 500, 503])
async def test_transient_statuses_and_transport_errors_are_unavailable(status: int) -> None:
    transport = ScriptedTransport()
    provider = _provider(transport)
    transport.responses = [TransportResponse(status, b""), MediaTransportError("timeout")]
    for _ in range(2):
        with pytest.raises(MediaProviderUnavailable):
            await provider.generate(REQUEST, idempotency_key="k")


@pytest.mark.parametrize("status", [301, 400, 401, 403, 404, 422])
async def test_other_statuses_are_refusals(status: int) -> None:
    transport = ScriptedTransport()
    transport.responses = [TransportResponse(status, b"")]
    with pytest.raises(MediaProviderError) as caught:
        await _provider(transport).generate(REQUEST, idempotency_key="k")
    assert not isinstance(caught.value, MediaProviderUnavailable)


@pytest.mark.parametrize(
    "response",
    [
        TransportResponse(200, b"not json"),
        TransportResponse(200, b"[1]"),
        _json(state="running"),
        _json(operation_id="../etc", state="running"),
        _json(operation_id="op", state="exploded"),
    ],
)
async def test_a_malformed_answer_is_a_refusal(response: TransportResponse) -> None:
    transport = ScriptedTransport()
    transport.responses = [response]
    with pytest.raises(MediaProviderError):
        await _provider(transport).generate(REQUEST, idempotency_key="k")


async def test_an_operation_id_that_is_not_a_name_never_reaches_a_url() -> None:
    transport = ScriptedTransport()
    provider = _provider(transport)
    with pytest.raises(MediaProviderError, match="not a name"):
        await provider.poll_or_resume(MediaJob("m", "../../admin", MediaJobState.RUNNING))
    assert transport.calls == []


class _FakeStream:
    def __init__(self, data: bytes, status: int = 200) -> None:
        self._data, self.status = data, status

    def read(self, limit: int) -> bytes:
        return self._data[:limit]

    def __enter__(self) -> "_FakeStream":
        return self

    def __exit__(self, *exc: object) -> None:
        return None


async def test_the_urllib_transport_maps_success_http_errors_and_failures(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import urllib.error

    transport = UrllibMediaTransport()
    outcomes: list[object] = [
        _FakeStream(b"ok"),
        urllib.error.HTTPError("u", 418, "teapot", {}, io.BytesIO(b"no")),  # type: ignore[arg-type]
        urllib.error.URLError("refused"),
        TimeoutError(),
        _FakeStream(b"0123456789"),
    ]

    def fake_open(request, timeout):  # type: ignore[no-untyped-def]
        nxt = outcomes.pop(0)
        if isinstance(nxt, BaseException):
            raise nxt
        return nxt

    monkeypatch.setattr(transport._opener, "open", fake_open)
    send = {"headers": {}, "body": None, "timeout": 1.0, "max_bytes": 100}
    ok = await transport.request("GET", "http://x", **send)  # type: ignore[arg-type]
    assert (ok.status, ok.body) == (200, b"ok")
    teapot = await transport.request("GET", "http://x", **send)  # type: ignore[arg-type]
    assert (teapot.status, teapot.body) == (418, b"no")
    for _ in range(2):
        with pytest.raises(MediaTransportError):
            await transport.request("GET", "http://x", **send)  # type: ignore[arg-type]
    with pytest.raises(MediaTransportError, match="size limit"):
        await transport.request("GET", "http://x", headers={}, body=None, timeout=1.0, max_bytes=5)


def test_the_transport_never_follows_a_redirect() -> None:
    from vibey.infrastructure.engine.services._no_redirect import _NoRedirect

    assert _NoRedirect().redirect_request() is None
