# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The consumer-side port for pinned sovereign chat runs, and its in-memory fakes (#520)."""

import dataclasses

import pytest

from tests.fakes.sovereign_chat import InMemoryRoutedChatRecorder, InMemorySovereignChat
from vibey.application.engine.contracts.pinned_chat_request import PinnedChatRequest
from vibey.application.engine.contracts.routed_chat_answer import RoutedChatAnswer
from vibey.application.engine.services.recording_sovereign_chat import RecordingSovereignChat
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.loop import Loop


def _request(**changes: object) -> PinnedChatRequest:
    fields = {
        "system": "s",
        "user": "u",
        "schema": {"type": "object"},
        "model_pin": None,
        "num_ctx": 1,
        "caller": "design",
    }
    return PinnedChatRequest(**{**fields, **changes})  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"num_ctx": 0}, "num_ctx must be at least 1"),
        ({"caller": "  "}, "caller must name the asking component"),
        ({"model_pin": " "}, "model_pin must be None or a model name"),
    ],
)
def test_a_request_that_cannot_be_routed_is_refused(
    changes: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        _request(**changes)


def test_routed_answer_carries_no_capacity_or_completion_field() -> None:
    assert {f.name for f in dataclasses.fields(RoutedChatAnswer)} == {
        "value",
        "loop_id",
        "engine_id",
        "seat",
        "model",
        "run_id",
    }


async def test_fake_chat_answers_in_order_and_records_requests() -> None:
    chat = InMemorySovereignChat([{"n": 1}, {"n": 2}])
    first, second = _request(user="a"), _request(user="b")

    answers = [await chat.ask(first), await chat.ask(second)]

    assert [a.value for a in answers] == [{"n": 1}, {"n": 2}]
    assert [a.run_id for a in answers] == ["fake-run-1", "fake-run-2"]
    assert chat.requests == [first, second]
    assert answers[0].loop_id == Loop.SOVEREIGNLOOP.value
    assert answers[0].engine_id == EngineId.GPTOSSLOOP.value


async def test_fake_chat_seat_is_the_model_slug() -> None:
    chat = InMemorySovereignChat([{}, {}], model="Qwen3:14b")

    pinned = await chat.ask(_request(model_pin="gpt-oss:20b"))
    unpinned = await chat.ask(_request())

    assert (pinned.model, pinned.seat) == ("gpt-oss:20b", "gpt-oss-20b")
    assert (unpinned.model, unpinned.seat) == ("Qwen3:14b", "qwen3-14b")


async def test_fake_chat_refuses_when_exhausted_and_refuses_a_non_object() -> None:
    with pytest.raises(LookupError, match="no scripted sovereign answer left"):
        await InMemorySovereignChat([]).ask(_request())
    with pytest.raises(ValueError, match="expected a JSON object, got list"):
        await InMemorySovereignChat([[1]]).ask(_request())  # type: ignore[list-item]


async def test_fake_recorder_keeps_every_record() -> None:
    recorder, chat = InMemoryRoutedChatRecorder(), InMemorySovereignChat([{}])
    request = _request()
    answer = await chat.ask(request)

    await recorder.record(request, answer)

    assert recorder.records == [(request, answer)]


async def test_every_routed_answer_is_recorded_before_it_is_returned() -> None:
    recorder, port = InMemoryRoutedChatRecorder(), InMemorySovereignChat([{"n": 1}])
    request = _request()

    answer = await RecordingSovereignChat(port, recorder).ask(request)

    assert recorder.records == [(request, answer)]
    assert port.requests == [request]


async def test_a_refused_ask_records_nothing() -> None:
    recorder = InMemoryRoutedChatRecorder()

    with pytest.raises(LookupError):
        await RecordingSovereignChat(InMemorySovereignChat([]), recorder).ask(_request())

    assert recorder.records == []
