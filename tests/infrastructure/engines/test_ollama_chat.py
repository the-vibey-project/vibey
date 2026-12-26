# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one Ollama client every sovereign provider talks to the local model through."""

import json

import pytest

from tests.fakes.engines import RecordingModelTurns
from tests.fakes.http import InMemoryHttpServer, ScriptedOllamaTransport
from tests.fakes.system import FakeClock
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.output_budget_exhausted import OutputBudgetExhausted
from vibey.domain.engine.services.sovereign_model import SovereignModel
from vibey.infrastructure.engine.services.interfaces.ollama_chat_client_interface import (
    OllamaChatClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_transport_interface import (
    OllamaTransportInterface,
)
from vibey.infrastructure.engine.services.ollama_chat import OllamaChat
from vibey.infrastructure.engine.services.ollama_chat_client import OllamaChatClient
from vibey.infrastructure.engine.services.urllib_ollama_transport import UrllibOllamaTransport


def _answering(content: str) -> ScriptedOllamaTransport:
    return ScriptedOllamaTransport({"message": {"content": content}})


def test_the_defaults_are_todays_endpoint_and_model() -> None:
    """Configurable, and nothing about an unconfigured install changes (ADR-0018)."""
    client = OllamaChatClient()
    assert client.base_url == OllamaChat.DEFAULT_OLLAMA_URL == "http://127.0.0.1:11434"
    assert client.model == OllamaChat.DEFAULT_OLLAMA_MODEL == SovereignModel.default_sovereign_tag()
    assert OllamaChat.DEFAULT_OLLAMA_TIMEOUT == 900
    assert isinstance(client, OllamaChatClientInterface)
    assert isinstance(UrllibOllamaTransport(), OllamaTransportInterface)


def test_the_environment_chooses_the_endpoint_model_and_timeout() -> None:
    """VIBEY_OLLAMA_URL is the name vibey-gh's local-review fallback already reads, so one
    setting points both at the same server."""
    assert OllamaChat.OLLAMA_URL_ENV == "VIBEY_OLLAMA_URL"
    assert OllamaChat.OLLAMA_MODEL_ENV == "VIBEY_OLLAMA_MODEL"
    assert OllamaChat.OLLAMA_TIMEOUT_ENV == "VIBEY_OLLAMA_TIMEOUT"
    client = OllamaChatClient.from_environment(
        {
            OllamaChat.OLLAMA_URL_ENV: "https://gpu-box.internal:8443/",
            OllamaChat.OLLAMA_MODEL_ENV: "qwen2.5-coder:32b",
            OllamaChat.OLLAMA_TIMEOUT_ENV: "120",
            OllamaChat.OLLAMA_CONTEXT_ENV: "8192",
            OllamaChat.OLLAMA_OUTPUT_ENV: "1024",
        }
    )
    assert client.base_url == "https://gpu-box.internal:8443"
    assert client.model == "qwen2.5-coder:32b"
    assert client._timeout == 120
    assert client._output_ceiling == 1024


def test_invalid_context_configuration_is_rejected() -> None:
    with pytest.raises(ConfigError, match="VIBEY_OLLAMA_CONTEXT"):
        OllamaChatClient(context_ceiling=1024)
    with pytest.raises(ConfigError, match="VIBEY_OLLAMA_CONTEXT"):
        OllamaChatClient.from_environment({OllamaChat.OLLAMA_CONTEXT_ENV: "wide"})
    with pytest.raises(ConfigError, match="VIBEY_OLLAMA_OUTPUT"):
        OllamaChatClient(output_ceiling=0)
    with pytest.raises(ConfigError, match="VIBEY_OLLAMA_OUTPUT"):
        OllamaChatClient.from_environment({OllamaChat.OLLAMA_OUTPUT_ENV: "many"})


def test_valid_fit_overrides_defaults_and_stale_fit_is_ignored(tmp_path) -> None:
    fit = tmp_path / "fit.json"
    fit.write_text(
        json.dumps(
            {
                "url": OllamaChat.DEFAULT_OLLAMA_URL,
                "model": OllamaChat.DEFAULT_OLLAMA_MODEL,
                "revision": "abc",
                "prompt_shape": {"system_chars": 1, "user_chars": 1},
                "selected_fit": {"valid": True, "context": 4096, "output": 1024},
            }
        ),
        encoding="utf-8",
    )
    client = OllamaChatClient.from_environment(
        {OllamaChat.OLLAMA_FIT_ENV: str(fit), OllamaChat.VIBEY_REVISION_ENV: "abc"}
    )
    assert client.context_window(100) == 4096
    assert client._output_ceiling == 1024
    stale = OllamaChatClient.from_environment(
        {OllamaChat.OLLAMA_FIT_ENV: str(fit), OllamaChat.VIBEY_REVISION_ENV: "different"}
    )
    assert stale._output_ceiling == 2048


def test_the_probe_selected_fit_schema_is_consumed_without_translation(tmp_path) -> None:
    """The probe persists ``valid``; the runtime must accept that exact record shape."""
    fit = tmp_path / "fit.json"
    fit.write_text(
        json.dumps(
            {
                "url": OllamaChat.DEFAULT_OLLAMA_URL,
                "model": OllamaChat.DEFAULT_OLLAMA_MODEL,
                "revision": "probe-head",
                "prompt_shape": {"system_chars": 22, "user_chars": 20},
                "selected_fit": {
                    "ok": True,
                    "valid": True,
                    "context": 8192,
                    "output": 1024,
                    "elapsed_seconds": 1.25,
                },
            }
        ),
        encoding="utf-8",
    )

    assert OllamaChat._load_fit(
        str(fit), OllamaChat.DEFAULT_OLLAMA_URL, OllamaChat.DEFAULT_OLLAMA_MODEL, "probe-head"
    ) == {
        "context": 8192,
        "output": 1024,
        "max_prompt_chars": 42,
    }


@pytest.mark.parametrize(
    "record",
    [
        {"url": "other", "model": OllamaChat.DEFAULT_OLLAMA_MODEL},
        {
            "url": OllamaChat.DEFAULT_OLLAMA_URL,
            "model": OllamaChat.DEFAULT_OLLAMA_MODEL,
            "selected_fit": {},
        },
        {
            "url": OllamaChat.DEFAULT_OLLAMA_URL,
            "model": OllamaChat.DEFAULT_OLLAMA_MODEL,
            "selected_fit": {"valid": True, "context": 1024, "output": 0},
        },
    ],
)
def test_invalid_fit_records_are_ignored(tmp_path, record) -> None:
    fit = tmp_path / "fit.json"
    fit.write_text(json.dumps(record), encoding="utf-8")
    assert (
        OllamaChat._load_fit(
            str(fit), OllamaChat.DEFAULT_OLLAMA_URL, OllamaChat.DEFAULT_OLLAMA_MODEL, None
        )
        is None
    )
    assert (
        OllamaChat._load_fit(
            str(tmp_path / "missing.json"),
            OllamaChat.DEFAULT_OLLAMA_URL,
            OllamaChat.DEFAULT_OLLAMA_MODEL,
            None,
        )
        is None
    )


def test_an_explicit_model_beats_the_environment_and_empty_counts_as_unset() -> None:
    """--ollama-model wins over VIBEY_OLLAMA_MODEL; an empty variable is the shell's
    `${VAR:-default}` reading of it, which the workflows already use."""
    chosen = OllamaChatClient.from_environment(
        {OllamaChat.OLLAMA_MODEL_ENV: "from-env"}, model="from-flag"
    )
    assert chosen.model == "from-flag"
    empty = OllamaChatClient.from_environment(
        {
            OllamaChat.OLLAMA_URL_ENV: "",
            OllamaChat.OLLAMA_MODEL_ENV: "",
            OllamaChat.OLLAMA_TIMEOUT_ENV: "",
        }
    )
    assert empty.base_url == OllamaChat.DEFAULT_OLLAMA_URL
    assert empty.model == OllamaChat.DEFAULT_OLLAMA_MODEL
    assert empty._timeout == OllamaChat.DEFAULT_OLLAMA_TIMEOUT


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://127.0.0.1:11434",
        "data:text/plain,hello",
        "127.0.0.1:11434",
        "http://",
        "",
    ],
)
def test_only_an_http_endpoint_with_a_host_is_accepted(url: str) -> None:
    """`urlopen` also speaks file:, ftp: and data:. A typo in the endpoint must fail at
    startup, naming the variable to fix, not read a local file and call it an answer."""
    with pytest.raises(ConfigError, match="VIBEY_OLLAMA_URL: .*http\\(s\\) URL with a host"):
        OllamaChatClient(base_url=url)


def test_a_refused_endpoint_is_named_and_never_echoed() -> None:
    """A URL can carry `user:token@`, and this message reaches a terminal, a log and a CI
    transcript: it names the variable, never the value."""
    with pytest.raises(ConfigError) as refused:
        OllamaChatClient(base_url="ftp://operator:s3cret-token@gpu-box/")

    assert refused.value.path == "VIBEY_OLLAMA_URL"
    assert "s3cret-token" not in str(refused.value)


def test_the_environment_url_is_checked_too() -> None:
    with pytest.raises(ConfigError, match="VIBEY_OLLAMA_URL"):
        OllamaChatClient.from_environment({OllamaChat.OLLAMA_URL_ENV: "file:///tmp/ollama"})


def test_a_blank_model_or_a_bad_timeout_is_refused() -> None:
    with pytest.raises(ConfigError, match="VIBEY_OLLAMA_MODEL: the local model name is empty"):
        OllamaChatClient(model="   ")
    with pytest.raises(ConfigError, match="VIBEY_OLLAMA_TIMEOUT: must be a positive number"):
        OllamaChatClient(timeout=0)
    with pytest.raises(ConfigError, match="VIBEY_OLLAMA_TIMEOUT: must be a whole number"):
        OllamaChatClient.from_environment({OllamaChat.OLLAMA_TIMEOUT_ENV: "soon"})
    with pytest.raises(ConfigError, match="must be a positive number, got -5"):
        OllamaChatClient.from_environment({OllamaChat.OLLAMA_TIMEOUT_ENV: "-5"})


@pytest.mark.asyncio
async def test_a_question_goes_out_constrained_and_deterministic() -> None:
    transport = _answering('{"answer": 42}')
    client = OllamaChatClient(
        base_url="http://model-host:11434/", model="m:1", timeout=30, transport=transport
    )
    schema = {"type": "object", "properties": {"answer": {"type": "integer"}}}

    answer = await client.ask("be terse", "what is it?", schema)

    assert answer == {"answer": 42}
    ((url, payload, timeout),) = transport.calls
    assert url == "http://model-host:11434/api/chat"
    assert timeout == 30
    assert payload["model"] == "m:1"
    assert payload["messages"] == [
        {"role": "system", "content": f"{OllamaChat.MODEL_VOICE_CONTRACT}\n\nbe terse"},
        {"role": "user", "content": "what is it?"},
    ]
    # Constrained decoding is the whole reason the sovereign path is reliable: the schema
    # is compiled to a grammar, so malformed JSON is unreachable rather than unlikely.
    assert payload["format"] == schema
    assert payload["stream"] is False
    assert payload["options"] == {"temperature": 0, "num_ctx": 4096, "num_predict": 2048}


@pytest.mark.asyncio
async def test_a_gateway_that_is_not_ollama_cannot_pass_for_an_answer() -> None:
    """Constrained decoding guarantees the schema only if the thing on the other end is
    actually Ollama. This is a process boundary, so the shape is asserted, not trusted."""
    with pytest.raises(ValueError, match="expected a JSON object, got list"):
        await OllamaChatClient(transport=_answering("[1, 2, 3]")).ask("s", "u", {})
    for body in ({"nothing": "useful"}, {"message": "flat"}, {"message": {"content": 7}}):
        with pytest.raises(ValueError, match="no message content"):
            await OllamaChatClient(transport=ScriptedOllamaTransport(body)).ask("s", "u", {})


@pytest.mark.asyncio
async def test_empty_schema_reply_retries_once_in_json_mode() -> None:
    transport = ScriptedOllamaTransport(
        *[{"message": {"content": ""}}, {"message": {"content": '{"ok": true}'}}]
    )
    assert await OllamaChatClient(transport=transport).ask("s", "u", {"type": "object"}) == {
        "ok": True
    }
    assert len(transport.calls) == 2
    assert transport.calls[0][1]["format"] == {"type": "object"}
    assert transport.calls[1][1]["format"] == "json"


@pytest.mark.asyncio
async def test_empty_json_fallback_is_rejected() -> None:
    transport = ScriptedOllamaTransport(
        *[{"message": {"content": ""}}, {"message": {"content": ""}}]
    )
    with pytest.raises(ValueError, match="empty message content"):
        await OllamaChatClient(transport=transport).ask("s", "u", {"type": "object"})


@pytest.mark.asyncio
async def test_empty_json_mode_is_retried_once() -> None:
    transport = ScriptedOllamaTransport(
        *[{"message": {"content": ""}}, {"message": {"content": '{"ok": true}'}}]
    )

    result = await OllamaChatClient(transport=transport).ask("s", "u", "json")

    assert result == {"ok": True}
    assert len(transport.calls) == 2


def test_the_context_window_is_sized_to_the_prompt() -> None:
    """Ollama's default window is far smaller than a full ledger, and overflowing it
    degrades generation from seconds to never-finishes rather than erroring."""
    client = OllamaChatClient()
    assert client.context_window(0) == 4096
    assert client.context_window(300_000) == OllamaChat.DEFAULT_OLLAMA_CONTEXT == 8192
    assert 4096 < client.context_window(10_000) < OllamaChat.DEFAULT_OLLAMA_CONTEXT


def test_the_context_ceiling_is_configurable_and_user_context_is_bounded() -> None:
    transport = _answering('{"ok": true}')
    client = OllamaChatClient(context_ceiling=8192, transport=transport)

    import asyncio

    asyncio.run(client.ask("system", "x" * 100_000, {"type": "object"}))
    sent = transport.calls[0][1]
    content = sent["messages"][1]["content"]
    assert isinstance(content, str)
    assert len(content) <= (8192 - client.CONTEXT_RESERVE) * client.CHARS_PER_TOKEN + 80
    assert "context elided by sovereign client" in content
    assert sent["options"]["num_ctx"] == 8192
    assert sent["options"]["num_predict"] == 2048


@pytest.mark.asyncio
async def test_the_transport_posts_json_and_returns_the_decoded_body() -> None:
    url = "http://127.0.0.1:11434/api/chat"
    server = InMemoryHttpServer()
    server.route("POST", url, body=b'{"message": {"content": "{}"}}')

    body = await UrllibOllamaTransport(opener=server).post_json(url, {"a": 1}, timeout=7)

    assert body == {"message": {"content": "{}"}}
    assert server.requests[0].timeout == 7
    assert server.json(0) == {"a": 1}
    assert server.requests[0].headers["content-type"] == "application/json"


@pytest.mark.asyncio
async def test_the_transport_refuses_a_non_object_response() -> None:
    url = "https://127.0.0.1:11434/api/chat"
    server = InMemoryHttpServer()
    server.route("POST", url, body=b"[1, 2]")

    with pytest.raises(ValueError, match="non-object response"):
        await UrllibOllamaTransport(opener=server).post_json(url, {}, timeout=1)


@pytest.mark.asyncio
async def test_the_transport_refuses_a_non_http_url_before_opening_anything() -> None:
    """Safe on its own, not only behind the client's construction-time check."""
    server = InMemoryHttpServer()

    with pytest.raises(ValueError, match="refusing a non-HTTP model endpoint"):
        await UrllibOllamaTransport(opener=server).post_json("file:///etc/passwd", {}, timeout=1)
    assert server.requests == []


# A real reply from gpt-oss:20b, recorded from a local Ollama on 2026-09-22 (POST
# /api/chat, stream false, the one user message below). GPT-OSS answers on two channels:
# `thinking` carries its reasoning and `content` the answer, and only `content` is read.
GPT_OSS_20B_REPLY: dict[str, object] = {
    "model": "gpt-oss:20b",
    "created_at": "2026-09-22T15:07:14.136724Z",
    "message": {
        "role": "assistant",
        "content": '{"ok": true}',
        "thinking": 'User says: "Reply with {"ok": true} and nothing else". So just '
        "output that JSON exactly. No additional explanation.",
    },
    "done": True,
    "done_reason": "stop",
    "total_duration": 1850002459,
    "load_duration": 39364084,
    "prompt_eval_count": 77,
    "prompt_eval_cached_count": 72,
    "prompt_eval_duration": 116239000,
    "eval_count": 41,
    "eval_duration": 1616024000,
}


@pytest.mark.asyncio
async def test_a_gpt_oss_reply_is_read_from_its_content_never_its_thinking() -> None:
    message = GPT_OSS_20B_REPLY["message"]
    assert isinstance(message, dict) and message["thinking"]  # a real reasoning channel
    client = OllamaChatClient(transport=ScriptedOllamaTransport(GPT_OSS_20B_REPLY))
    assert await client.ask("system", "user", {"type": "object"}) == {"ok": True}


@pytest.mark.asyncio
async def test_thinking_alone_is_no_answer() -> None:
    reply: dict[str, object] = {"message": {"role": "assistant", "thinking": '{"ok": true}'}}
    client = OllamaChatClient(transport=ScriptedOllamaTransport(reply))
    with pytest.raises(ValueError, match="no message content"):
        await client.ask("system", "user", {"type": "object"})


def _cut_short(content: str = "", *, prompt_tokens: int | None = 1000) -> dict[str, object]:
    """gpt-oss:20b's reply when reasoning spends the whole budget (observed live)."""
    body: dict[str, object] = {
        "done_reason": "length",
        "message": {"role": "assistant", "content": content, "thinking": "Let me think..."},
    }
    if prompt_tokens is not None:
        body["prompt_eval_count"] = prompt_tokens
    return body


@pytest.mark.asyncio
async def test_a_reply_cut_short_by_its_budget_is_retried_once_with_room_to_finish() -> None:
    """done_reason=length with empty content: the reasoning ate the budget. The retry
    doubles the budget within the context ceiling and asks for lighter reasoning."""
    transport = ScriptedOllamaTransport(
        *[_cut_short(), {"done_reason": "stop", "message": {"content": '{"ok": true}'}}]
    )

    result = await OllamaChatClient(transport=transport).ask("s", "u", "json")

    assert result == {"ok": True}
    first, second = (call[1] for call in transport.calls)
    assert "think" not in first
    assert first["options"] == {"temperature": 0, "num_ctx": 4096, "num_predict": 2048}
    assert second["think"] == "low"
    assert second["format"] == "json"
    # 1000 prompt tokens (reported by the server) + a doubled 4096-token budget.
    assert second["options"] == {"temperature": 0, "num_ctx": 5096, "num_predict": 4096}


@pytest.mark.asyncio
async def test_a_second_cut_short_reply_is_a_typed_capacity_failure() -> None:
    transport = ScriptedOllamaTransport(*[_cut_short(), _cut_short()])

    with pytest.raises(OutputBudgetExhausted) as caught:
        await OllamaChatClient(model="gpt-oss:20b", transport=transport).ask("s", "u", "json")

    assert caught.value.failure_class is FailureClass.CAPACITY
    assert (caught.value.output_tokens, caught.value.context_tokens) == (4096, 5096)
    assert "VIBEY_OLLAMA_OUTPUT" in str(caught.value)
    assert len(transport.calls) == 2  # bounded: never a third request


@pytest.mark.asyncio
async def test_truncated_json_or_a_missing_message_at_the_limit_is_cut_short_too() -> None:
    for first in (_cut_short('{"questions": [{"te'), {"done_reason": "length"}):
        transport = ScriptedOllamaTransport(*[first, {"message": {"content": '{"ok": 1}'}}])
        assert await OllamaChatClient(transport=transport).ask("s", "u", "json") == {"ok": 1}
        assert len(transport.calls) == 2


@pytest.mark.asyncio
async def test_a_whole_answer_that_ends_at_the_limit_is_accepted_without_a_retry() -> None:
    transport = ScriptedOllamaTransport(*[_cut_short('{"ok": true}')])
    assert await OllamaChatClient(transport=transport).ask("s", "u", "json") == {"ok": True}
    assert len(transport.calls) == 1


@pytest.mark.asyncio
async def test_the_widened_budget_never_outgrows_the_context_ceiling() -> None:
    """With the prompt estimated (no prompt_eval_count) and nearly filling the window,
    the retry grows the budget only as far as the window allows, not to double."""
    transport = ScriptedOllamaTransport(
        *[_cut_short(prompt_tokens=None), {"message": {"content": '{"ok": true}'}}]
    )
    client = OllamaChatClient(
        context_ceiling=8192, retry_context=8192, retry_think=None, transport=transport
    )

    await client.ask("s", "x" * 18_000, "json")  # ~6000 estimated prompt tokens

    second = transport.calls[1][1]
    assert "think" not in second  # "none" keeps the model's own reasoning default
    first = transport.calls[0][1]
    messages = first["messages"]
    assert isinstance(messages, list)
    prompt_chars = sum(len(message["content"]) for message in messages)
    expected = min(2048 * 2, max(2048, 8192 - prompt_chars // 3))
    assert second["options"]["num_predict"] == expected
    assert second["options"]["num_ctx"] == 8192


def test_the_retry_reasoning_level_is_configurable_and_checked() -> None:
    assert OllamaChat.OLLAMA_RETRY_THINK_ENV == "VIBEY_OLLAMA_RETRY_THINK"
    assert OllamaChatClient.from_environment({})._retry_think == "low"
    high = OllamaChatClient.from_environment({OllamaChat.OLLAMA_RETRY_THINK_ENV: " HIGH "})
    assert high._retry_think == "high"
    unset = OllamaChatClient.from_environment({OllamaChat.OLLAMA_RETRY_THINK_ENV: "none"})
    assert unset._retry_think is None
    off = OllamaChatClient.from_environment({OllamaChat.OLLAMA_RETRY_THINK_ENV: "false"})
    assert off._retry_think is False
    with pytest.raises(ConfigError, match="VIBEY_OLLAMA_RETRY_THINK: must be one of"):
        OllamaChatClient.from_environment({OllamaChat.OLLAMA_RETRY_THINK_ENV: "loud"})
    with pytest.raises(ConfigError, match="VIBEY_OLLAMA_RETRY_THINK: must be one of"):
        OllamaChatClient(retry_think="loud")


@pytest.mark.asyncio
async def test_the_temperature_defaults_to_zero_and_follows_the_environment() -> None:
    plain = ScriptedOllamaTransport(*[{"message": {"content": '{"ok": 1}'}}])
    warm = ScriptedOllamaTransport(*[{"message": {"content": '{"ok": 1}'}}])

    await OllamaChatClient.from_environment({}, transport=plain).ask("s", "u", "json")
    await OllamaChatClient.from_environment(
        {"VIBEY_OLLAMA_TEMPERATURE": " 0.6 "}, transport=warm
    ).ask("s", "u", "json")

    assert plain.calls[0][1]["options"]["temperature"] == 0
    assert warm.calls[0][1]["options"]["temperature"] == 0.6


@pytest.mark.parametrize("bad", ["hot", "-0.1", "2.5"])
def test_a_temperature_that_is_not_a_number_in_range_is_refused(bad: str) -> None:
    with pytest.raises(ConfigError, match="VIBEY_OLLAMA_TEMPERATURE"):
        OllamaChatClient.from_environment({"VIBEY_OLLAMA_TEMPERATURE": bad})


# -- the turn seam (7.c, 8.g) -----------------------------------------------------------

_USAGE: dict[str, object] = {
    "prompt_eval_count": 77,
    "eval_count": 41,
    "total_duration": 1_850_002_459,
    "load_duration": 39_364_084,
    "prompt_eval_duration": 116_239_000,
    "eval_duration": 1_616_024_000,
}
_TIMINGS = {"total_ms": 1850, "load_ms": 39, "prompt_eval_ms": 116, "eval_ms": 1616}


def _reply(content: str = '{"ok": true}', **usage: object) -> dict[str, object]:
    return {"message": {"content": content}, **(usage or _USAGE)}


class _Unreachable:
    async def post_json(self, *args: object, **kwargs: object) -> dict[str, object]:
        raise OSError("connection refused")


async def test_an_exchange_is_reported_before_and_after_the_request() -> None:
    turns = RecordingModelTurns()
    seen_at_send: list[int] = []

    class Watching:
        async def post_json(
            self, url: str, payload: dict[str, object], *, timeout: int
        ) -> dict[str, object]:
            seen_at_send.extend((len(turns.starts), len(turns.ends)))
            self.payload = payload
            return _reply()

    transport = Watching()
    clock = FakeClock()
    client = OllamaChatClient(transport=transport, turns=turns, clock=clock)
    schema = {"type": "object", "required": ["questions", "a", 3]}
    await client.ask("system", "user", schema)

    assert seen_at_send == [1, 0]
    (start,), (end,) = turns.starts, turns.ends
    assert start.model == client.model and start.endpoint == client.base_url
    messages = transport.payload["messages"]
    assert start.prompt_chars == sum(len(m["content"]) for m in messages)  # type: ignore[index, attr-defined]
    assert start.num_ctx == transport.payload["options"]["num_ctx"]  # type: ignore[index]
    assert start.answer_keys == ("a", "questions")
    assert start.started_at == clock.now() == end.ended_at
    assert end.start is start and end.error is None and end.attempts == 1


async def test_tokens_and_server_timings_come_from_the_response() -> None:
    turns = RecordingModelTurns()
    client = OllamaChatClient(transport=ScriptedOllamaTransport(_reply()), turns=turns)
    await client.ask("s", "u", "json")

    (end,) = turns.ends
    assert (end.input_tokens, end.output_tokens) == (77, 41)
    assert dict(end.server_timings) == _TIMINGS
    assert end.ended_at.tzinfo is not None


async def test_an_unparseable_answer_is_reported_with_its_error_then_raised() -> None:
    turns = RecordingModelTurns()
    client = OllamaChatClient(transport=ScriptedOllamaTransport(_reply("not json")), turns=turns)
    with pytest.raises(ValueError):
        await client.ask("s", "u", "json")

    (end,) = turns.ends
    assert end.error is not None and end.error.startswith("JSONDecodeError")
    assert (end.input_tokens, end.output_tokens) == (77, 41)


async def test_a_transport_failure_is_reported_then_raised() -> None:
    turns = RecordingModelTurns()
    client = OllamaChatClient(transport=_Unreachable(), turns=turns)
    with pytest.raises(OSError, match="refused"):
        await client.ask("s", "u", "json")

    (end,) = turns.ends
    assert end.error == "OSError: connection refused"
    assert end.input_tokens is None and end.output_tokens is None
    assert dict(end.server_timings) == {} and end.attempts == 1


async def test_a_failing_turn_recorder_stops_the_call_before_the_model() -> None:
    turns = RecordingModelTurns()
    turns.fail_next_request(RuntimeError("ledger down"))
    transport = ScriptedOllamaTransport(_reply())
    client = OllamaChatClient(transport=transport, turns=turns)
    with pytest.raises(RuntimeError, match="ledger down"):
        await client.ask("s", "u", "json")

    assert transport.calls == [] and turns.starts == [] and turns.ends == []


async def test_a_boolean_count_is_not_a_token_count() -> None:
    turns = RecordingModelTurns()
    reply = _reply(prompt_eval_count=True, eval_count="4", total_duration=False)
    client = OllamaChatClient(transport=ScriptedOllamaTransport(reply), turns=turns)
    await client.ask("s", "u", "json")

    (end,) = turns.ends
    assert end.input_tokens is None and end.output_tokens is None
    assert dict(end.server_timings) == {}


async def test_without_a_recorder_nothing_changes() -> None:
    transport = ScriptedOllamaTransport(_reply())
    assert await OllamaChatClient(transport=transport).ask("s", "u", "json") == {"ok": True}
    assert len(transport.calls) == 1


@pytest.mark.parametrize("schema", ["json", {"type": "object"}, {"required": "questions"}])
async def test_a_schema_without_a_required_list_reports_no_answer_keys(
    schema: str | dict[str, object],
) -> None:
    turns = RecordingModelTurns()
    client = OllamaChatClient(transport=ScriptedOllamaTransport(_reply()), turns=turns)
    await client.ask("s", "u", schema)
    assert turns.starts[0].answer_keys == ()


async def test_from_environment_passes_the_recorder_through() -> None:
    turns = RecordingModelTurns()
    clock = FakeClock()
    client = OllamaChatClient.from_environment(
        {}, transport=ScriptedOllamaTransport(_reply()), turns=turns, clock=clock
    )
    await client.ask("s", "u", "json")
    assert turns.starts[0].started_at == clock.now()


async def test_a_cut_short_reply_and_its_retry_are_one_turn_with_summed_usage() -> None:
    turns = RecordingModelTurns()
    first = {**_cut_short(), **_USAGE, "prompt_eval_count": 1000}
    client = OllamaChatClient(transport=ScriptedOllamaTransport(first, _reply()), turns=turns)
    await client.ask("s", "u", "json")

    (end,) = turns.ends
    assert len(turns.starts) == 1 and end.attempts == 2
    assert (end.input_tokens, end.output_tokens) == (1077, 82)
    assert dict(end.server_timings) == {key: value * 2 for key, value in _TIMINGS.items()}


async def test_an_exhausted_budget_is_reported_with_both_attempts_then_raised() -> None:
    turns = RecordingModelTurns()
    client = OllamaChatClient(transport=ScriptedOllamaTransport(_cut_short()), turns=turns)
    with pytest.raises(OutputBudgetExhausted):
        await client.ask("s", "u", "json")

    (end,) = turns.ends
    assert end.attempts == 2 and end.input_tokens == 2000
    assert end.error is not None and end.error.startswith("OutputBudgetExhausted")


async def test_a_recorder_that_fails_while_reporting_an_error_does_not_mask_it() -> None:
    turns = RecordingModelTurns()
    turns.fail_next_completion(RuntimeError("ledger down"))
    client = OllamaChatClient(transport=_Unreachable(), turns=turns)
    with pytest.raises(OSError, match="refused") as caught:
        await client.ask("s", "u", "json")

    assert any("ledger down" in note for note in caught.value.__notes__)


async def test_a_recorder_that_fails_after_an_answer_is_raised() -> None:
    turns = RecordingModelTurns()
    turns.fail_next_completion(RuntimeError("ledger down"))
    client = OllamaChatClient(transport=ScriptedOllamaTransport(_reply()), turns=turns)
    with pytest.raises(RuntimeError, match="ledger down"):
        await client.ask("s", "u", "json")
