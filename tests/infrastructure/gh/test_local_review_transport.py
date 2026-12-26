# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""vibey#542: local review and triage ask their model through a declared transport."""

from __future__ import annotations

from typing import Any

from vibey.infrastructure.gh.models.review_answer import ReviewAnswer
from vibey.infrastructure.gh.services.interfaces.review_transport_interface import (
    ReviewTransportInterface,
)
from vibey.infrastructure.gh.services.local_review import LocalReview
from vibey.infrastructure.gh.services.local_reviewer import LocalReviewer
from vibey.infrastructure.gh.services.ollama_review_transport import OllamaReviewTransport


class ScriptedReviewTransport:
    route = "scripted"

    def __init__(self, *verdicts: dict[str, Any]) -> None:
        self._verdicts = list(verdicts)
        self.calls: list[tuple[dict[str, Any], dict[str, Any]]] = []

    def ask(self, payload: dict[str, Any], **options: Any) -> ReviewAnswer:
        self.calls.append((payload, options))
        return ReviewAnswer(self._verdicts.pop(0), self.route, "scripted")


class RecordingChat:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any], dict[str, Any]]] = []

    def ask(self, base_url: str, payload: dict[str, Any], **options: Any) -> dict[str, Any]:
        self.calls.append((base_url, payload, options))
        return {"pass": True}


def test_the_direct_transport_sends_through_sized_chat_and_names_its_route() -> None:
    chat, sizer = RecordingChat(), LocalReview.CONTEXT_SIZER
    transport = OllamaReviewTransport("http://h:1/", chat=chat)  # type: ignore[arg-type]

    answer = transport.ask({"model": "m"}, sizer=sizer, timeout=30, what="diff", shown_chars=4)

    assert answer == ReviewAnswer({"pass": True}, "direct-ollama", "direct Ollama at http://h:1")
    assert chat.calls == [
        (
            "http://h:1/",
            {"model": "m"},
            {
                "sizer": sizer,
                "timeout": 30,
                "what": "diff",
                "shown_chars": 4,
                "deadline": None,
                "slot": None,
                "log": None,
                "opener": None,
            },
        )
    ]
    assert transport.route == "direct-ollama"
    assert isinstance(transport, ReviewTransportInterface)


def test_the_direct_transport_defaults_to_the_shared_sized_chat() -> None:
    assert OllamaReviewTransport("http://h:1").chat() is LocalReview.sized_chat()


def test_a_review_asks_the_injected_transport_the_one_review_request() -> None:
    transport = ScriptedReviewTransport({"pass": False})

    answer = LocalReviewer(transport).review("+ a\n", model="m", max_chars=1000, timeout=30)

    ((payload, options),) = transport.calls
    assert payload == LocalReview.review_payload("m", "+ a\n", 1000)
    assert (options["what"], options["shown_chars"], options["timeout"]) == ("diff", 4, 30)
    assert options["sizer"] is LocalReview.CONTEXT_SIZER
    assert (answer.verdict, answer.route) == ({"pass": False}, "scripted")


def test_a_triage_asks_with_the_triage_schema() -> None:
    transport = ScriptedReviewTransport({"summary": "s"})

    LocalReviewer(transport).triage("x" * 9, model="m", max_chars=5, timeout=30, think="low")

    ((payload, options),) = transport.calls
    assert payload == LocalReview.triage_payload("m", "x" * 9, 5, think="low")
    assert payload["format"] == LocalReview.TRIAGE_SCHEMA
    assert payload["think"] == "low"
    assert (options["what"], options["shown_chars"]) == ("issue", 5)


def test_the_two_named_calls_keep_returning_the_verdict() -> None:
    transport = ScriptedReviewTransport({"pass": True}, {"summary": "s"})

    review = LocalReview.call_ollama("http://h:1", "m", "+ a\n", 1000, 30, transport=transport)
    triage = LocalReview.call_ollama_triage(
        "http://h:1", "m", "issue", 1000, 30, transport=transport
    )

    assert (review, triage) == ({"pass": True}, {"summary": "s"})
