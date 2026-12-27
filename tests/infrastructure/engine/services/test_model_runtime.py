# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The loop reads which models Ollama holds, and unloads one on a switch (#578)."""

import json
import urllib.request
from io import BytesIO
from typing import Any

import pytest
import structlog

from tests.fakes.loops import FakeModelRuntime, FakeOllamaJsonTransport
from vibey.domain.engine.models.config_error import ConfigError
from vibey.infrastructure.engine.services.interfaces.model_runtime_interface import (
    ModelRuntimeInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_json_transport_interface import (
    OllamaJsonTransportInterface,
)
from vibey.infrastructure.engine.services.model_runtime import ModelRuntime
from vibey.infrastructure.engine.services.urllib_ollama_transport import UrllibOllamaTransport

BASE = "http://ollama:11434"


class _Opener:
    def __init__(self, body: object) -> None:
        self.body = body
        self.requests: list[urllib.request.Request] = []

    def __call__(self, request: urllib.request.Request, *, timeout: int) -> Any:
        self.requests.append(request)
        return BytesIO(json.dumps(self.body).encode())


def _runtime(transport: FakeOllamaJsonTransport) -> ModelRuntime:
    return ModelRuntime(base_url=f"{BASE}/", transport=transport)


async def test_get_json_is_a_bodyless_get_and_post_json_is_unchanged() -> None:
    opener = _Opener({"ok": True})
    transport = UrllibOllamaTransport(opener=opener)

    assert await transport.get_json(f"{BASE}/api/ps", timeout=3) == {"ok": True}
    assert await transport.post_json(f"{BASE}/api/x", {"a": 1}, timeout=3) == {"ok": True}

    get, post = opener.requests
    assert (get.get_method(), get.data, get.headers) == ("GET", None, {})
    assert (post.get_method(), post.data) == ("POST", b'{"a": 1}')
    assert post.headers == {"Content-type": "application/json"}


async def test_get_json_refuses_a_non_http_url_and_a_non_object() -> None:
    transport = UrllibOllamaTransport(opener=_Opener([1]))
    with pytest.raises(ValueError, match="non-HTTP"):
        await transport.get_json("file:///etc/passwd", timeout=1)
    with pytest.raises(ValueError, match="non-object"):
        await transport.get_json(f"{BASE}/api/ps", timeout=1)


async def test_loaded_lists_the_resident_models() -> None:
    body = {"models": [{"name": "gpt-oss:20b"}, {"name": 7}, "x", {"name": "qwen3:14b"}]}
    transport = FakeOllamaJsonTransport({f"{BASE}/api/ps": body})
    runtime = _runtime(transport)

    assert await runtime.loaded() == ("gpt-oss:20b", "qwen3:14b")
    assert runtime.base_url == BASE
    assert transport.calls == [("GET", f"{BASE}/api/ps", None, 10)]


@pytest.mark.parametrize(
    ("answers", "event"),
    [
        ({}, "model_runtime_unreachable"),
        ({f"{BASE}/api/ps": ValueError("not json")}, "model_runtime_unreachable"),
        ({f"{BASE}/api/ps": {"models": "none"}}, "model_runtime_unreadable"),
    ],
)
async def test_loaded_is_none_when_the_runtime_cannot_be_read(
    answers: dict[str, dict[str, object] | Exception], event: str
) -> None:
    with structlog.testing.capture_logs() as logs:
        assert await _runtime(FakeOllamaJsonTransport(answers)).loaded() is None

    assert [e["event"] for e in logs] == [event]


async def test_unload_asks_for_keep_alive_zero() -> None:
    transport = FakeOllamaJsonTransport({f"{BASE}/api/generate": {}})

    assert await _runtime(transport).unload("gpt-oss:20b") is True

    payload = {"model": "gpt-oss:20b", "keep_alive": 0}
    assert transport.calls == [("POST", f"{BASE}/api/generate", payload, 10)]


async def test_a_failed_unload_is_logged_and_false() -> None:
    with structlog.testing.capture_logs() as logs:
        assert await _runtime(FakeOllamaJsonTransport()).unload("m") is False

    assert [e["event"] for e in logs] == ["model_unload_failed"]


def test_a_bad_endpoint_is_refused() -> None:
    with pytest.raises(ConfigError):
        ModelRuntime(base_url="ftp://nope")


async def test_the_classes_and_fakes_satisfy_their_interfaces() -> None:
    assert isinstance(ModelRuntime(base_url=BASE), ModelRuntimeInterface)
    assert isinstance(UrllibOllamaTransport(), OllamaJsonTransportInterface)
    assert isinstance(FakeOllamaJsonTransport(), OllamaJsonTransportInterface)
    fake = FakeModelRuntime(("a", "b"))
    assert isinstance(fake, ModelRuntimeInterface)
    assert fake.base_url == "http://127.0.0.1:11434"
    assert await fake.unload("a") is True
    assert await fake.loaded() == ("b",)
    refused = FakeModelRuntime(None, unload_result=False)
    assert await refused.unload("a") is False
    assert (await refused.loaded(), refused.unloads) == (None, ["a"])
