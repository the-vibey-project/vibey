# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A chat client that asks through the sovereign-chat port, never Ollama directly (#521)."""

import pytest

from tests.fakes.sovereign_chat import InMemoryRoutedChatRecorder, InMemorySovereignChat
from vibey.application.engine.models.design_stage import DesignStage
from vibey.infrastructure.engine.services.gptossloop_design_provider import (
    GptossloopDesignProvider,
)
from vibey.infrastructure.engine.services.interfaces.loop_routed_chat_client_interface import (
    LoopRoutedChatClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_chat_client_interface import (
    OllamaChatClientInterface,
)
from vibey.infrastructure.engine.services.loop_routed_chat_client import LoopRoutedChatClient
from vibey.infrastructure.engine.services.ollama_chat import OllamaChat
from vibey.infrastructure.engine.services.ollama_chat_client import OllamaChatClient

SCHEMA: dict[str, object] = {"type": "object", "required": ["a"]}


def _client(
    port: InMemorySovereignChat,
    recorder: InMemoryRoutedChatRecorder,
    **options: str | None,
) -> LoopRoutedChatClient:
    return LoopRoutedChatClient(port=port, recorder=recorder, **options)  # type: ignore[arg-type]


async def test_ask_sends_one_pinned_request_and_returns_the_value() -> None:
    port, recorder = InMemorySovereignChat([{"a": 1}]), InMemoryRoutedChatRecorder()
    client = _client(port, recorder, model_pin=" qwen3:8b ", caller="vibey.test")

    assert await client.ask("the system", "the user", SCHEMA) == {"a": 1}

    [request] = port.requests
    assert request.system == f"{OllamaChat.MODEL_VOICE_CONTRACT}\n\nthe system"
    assert (request.user, request.schema) == ("the user", SCHEMA)
    assert (request.model_pin, request.caller) == ("qwen3:8b", "vibey.test")


async def test_json_mode_is_asked_as_an_object_schema() -> None:
    port = InMemorySovereignChat([{"a": 1}])

    await _client(port, InMemoryRoutedChatRecorder()).ask("s", "u", "json")

    assert port.requests[0].schema == {"type": "object"}


async def test_any_other_string_schema_is_refused_before_asking() -> None:
    port = InMemorySovereignChat([])

    with pytest.raises(ValueError, match="'yaml'"):
        await _client(port, InMemoryRoutedChatRecorder()).ask("s", "u", "yaml")

    assert port.requests == []


async def test_every_answer_is_recorded_with_its_request() -> None:
    port = InMemorySovereignChat([{"a": 1}, {"a": 2}])
    recorder = InMemoryRoutedChatRecorder()
    client = _client(port, recorder)

    await client.ask("s", "one", SCHEMA)
    await client.ask("s", "two", SCHEMA)

    assert [request for request, _ in recorder.records] == port.requests
    assert [answer.value for _, answer in recorder.records] == [{"a": 1}, {"a": 2}]
    assert {answer.seat for _, answer in recorder.records} == {recorder.records[0][1].seat}
    assert port.requests[0].caller == "vibey.sovereign-provider"


@pytest.mark.parametrize("size", [0, 10_000, 200_000])
async def test_num_ctx_matches_the_direct_client(size: int) -> None:
    port = InMemorySovereignChat([{"a": 1}])
    client = _client(port, InMemoryRoutedChatRecorder())

    assert client.context_window(size) == OllamaChatClient().context_window(size)
    await client.ask("s", "u" * size, SCHEMA)

    request = port.requests[0]
    assert request.num_ctx == client.context_window(len(request.system) + len(request.user))


def test_model_is_the_pin_or_the_default() -> None:
    port, recorder = InMemorySovereignChat([]), InMemoryRoutedChatRecorder()

    pinned = _client(port, recorder, model_pin="qwen3:8b")
    assert (pinned.model, pinned.model_pin) == ("qwen3:8b", "qwen3:8b")
    for blank in (None, "  "):
        client = _client(port, recorder, model_pin=blank)
        assert (client.model, client.model_pin) == (OllamaChat.DEFAULT_OLLAMA_MODEL, None)
    assert client.base_url == OllamaChat.DEFAULT_OLLAMA_URL


async def test_the_design_provider_runs_unchanged_over_the_loop() -> None:
    question = {"question_id": "q1", "text": "Who uses it?", "default": "devs", "blocking": False}
    port = InMemorySovereignChat([{"questions": [question]}])
    recorder = InMemoryRoutedChatRecorder()

    batch = await GptossloopDesignProvider(chat=_client(port, recorder)).batch(
        DesignStage.CONTEXT_FREE, []
    )

    assert tuple(q.question_id for q in batch.questions) == ("q1",)
    assert len(recorder.records) == 1


def test_client_satisfies_both_interfaces() -> None:
    client = _client(InMemorySovereignChat([]), InMemoryRoutedChatRecorder())

    assert isinstance(client, OllamaChatClientInterface)
    assert isinstance(client, LoopRoutedChatClientInterface)
