# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""vibey#612: review and triage go through sovereignloop when a broker can answer them."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from tests.fakes.local_review import LocalReviewHarness
from vibey.infrastructure.gh.models.pr_automation_fallback_config import (
    PrAutomationFallbackConfig,
)
from vibey.infrastructure.gh.models.review_answer import ReviewAnswer
from vibey.infrastructure.gh.models.review_refused import ReviewRefused
from vibey.infrastructure.gh.services.interfaces.review_route_chooser_interface import (
    ReviewRouteChooserInterface,
)
from vibey.infrastructure.gh.services.local_review import LocalReview
from vibey.infrastructure.gh.services.loop_review_transport import LoopReviewTransport
from vibey.infrastructure.gh.services.ollama_review_transport import OllamaReviewTransport
from vibey.infrastructure.gh.services.review_route_chooser import ReviewRouteChooser

BROKER = {"VIBEY_BUS_AMQP_URL": "amqp://u:p@h:5672/"}
COMMAND = ("vibey", "loop", "ask")


class Loop:
    """A loop transport that answers as scripted, or says why it cannot."""

    route = "sovereignloop"

    def __init__(self, reason: str | None = None, *, verdict: dict[str, Any] | None = None) -> None:
        self.reason = reason
        self.verdict = verdict or {}
        self.checked: list[str] = []
        self.asked: list[dict[str, Any]] = []

    def unavailable_reason(self, model: str) -> str | None:
        self.checked.append(model)
        return self.reason

    def ask(self, payload: dict[str, Any], **options: Any) -> ReviewAnswer:
        self.asked.append(payload)
        return ReviewAnswer(dict(self.verdict), self.route, "seat s1")


def chooser(environ: dict[str, str], loop: Loop) -> ReviewRouteChooser:
    return ReviewRouteChooser(environ=environ, loop=lambda command: loop)


def choose(picker: ReviewRouteChooser, route: str) -> tuple[Any, str]:
    return picker.choose(route=route, loop_command=COMMAND, base_url="http://h:1", model="m")


@pytest.mark.parametrize(
    ("route", "environ", "label"),
    [
        ("direct", BROKER, "direct Ollama: route = direct"),
        ("auto", {}, "direct Ollama: no broker configured"),
        ("auto", {"VIBEY_BUS_AMQP_URL": "  "}, "direct Ollama: no broker configured"),
    ],
)
def test_direct_routes_never_touch_the_loop(
    route: str, environ: dict[str, str], label: str
) -> None:
    loop = Loop()
    transport, said = choose(chooser(environ, loop), route)
    assert isinstance(transport, OllamaReviewTransport)
    assert said == label
    assert loop.checked == []


@pytest.mark.parametrize(("route", "environ"), [("auto", BROKER), ("loop", {})])
def test_the_loop_is_taken_only_once_something_on_it_answers(
    route: str, environ: dict[str, str]
) -> None:
    loop = Loop()
    transport, said = choose(chooser(environ, loop), route)
    assert (transport, said) == (loop, "via sovereignloop")
    assert loop.checked == ["m"]


def test_auto_goes_direct_and_says_so_when_nothing_on_the_loop_can_answer(
    capsys: pytest.CaptureFixture[str],
) -> None:
    transport, said = choose(chooser(BROKER, Loop("no seat is consuming")), "auto")
    assert isinstance(transport, OllamaReviewTransport)
    assert said == "direct Ollama: sovereignloop cannot answer"
    assert "no seat is consuming" in capsys.readouterr().err


def test_a_declared_loop_never_goes_direct() -> None:
    with pytest.raises(ReviewRefused, match="cannot answer: no seat") as refused:
        choose(chooser(BROKER, Loop("no seat is consuming")), "loop")
    assert refused.value.code == "model_unreachable"


def test_the_default_transports_and_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    picker = ReviewRouteChooser()
    assert isinstance(picker, ReviewRouteChooserInterface)
    assert choose(picker, "auto")[1] == "direct Ollama: no broker configured"
    # A command that cannot run is a loop that cannot answer.
    absent = ReviewRouteChooser(environ=BROKER)
    _, said = absent.choose(
        route="auto", loop_command=("/nonexistent/vibey",), base_url="http://h:1", model="m"
    )
    assert said == ReviewRouteChooser.NOT_ANSWERING
    assert isinstance(LoopReviewTransport(command=COMMAND), LoopReviewTransport)


class Fixed:
    """A chooser that hands out one scripted route."""

    def __init__(self, choice: Callable[[], tuple[Any, str]]) -> None:
        self.choice = choice

    def choose(
        self,
        *,
        route: str,
        loop_command: Sequence[str],
        base_url: str,
        model: str,
        opener: Callable[..., Any] | None = None,
    ) -> tuple[Any, str]:
        return self.choice()


def refuse() -> tuple[Any, str]:
    raise ReviewRefused("nothing can answer", code="model_unreachable")


VERDICT = {"pass": True, "summary": "fine", "findings": []}


def test_a_review_through_the_loop_says_so_on_the_verdict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    diff = tmp_path / "d.diff"
    diff.write_text("diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n")
    loop = Loop(verdict=VERDICT)
    harness = LocalReviewHarness()
    code = harness.review(["--diff", str(diff)], chooser=Fixed(lambda: (loop, "via sovereignloop")))
    out = capsys.readouterr()
    assert code == 0, out.err
    assert "— via sovereignloop]" in json.loads(out.out)["summary"]
    assert "route: via sovereignloop" in out.err
    assert loop.asked


def test_a_review_no_route_can_take_fails_closed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    diff = tmp_path / "d.diff"
    diff.write_text("diff --git a/x b/x\n")
    assert LocalReviewHarness().review(["--diff", str(diff)], chooser=Fixed(refuse)) == 1
    assert "nothing can answer" in capsys.readouterr().err


def test_a_triage_takes_the_chosen_route_and_names_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    issue = tmp_path / "issue.md"
    issue.write_text("it broke")
    loop = Loop(verdict={"summary": "a bug", "labels": [], "needs_human": False})
    code = LocalReview.triage(
        ["--issue", str(issue)], chooser=Fixed(lambda: (loop, "via sovereignloop"))
    )
    out = capsys.readouterr()
    assert code == 0, out.err
    assert "— via sovereignloop]" in json.loads(out.out)["summary"]
    assert LocalReview.triage(["--issue", str(issue)], chooser=Fixed(refuse)) == 1


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"route": "sometimes"}, "route must be auto, loop or direct"),
        ({"loop_command": ()}, "loop_command must name a program"),
        ({"loop_command": ("vibey", " ")}, "loop_command must name a program"),
        ({"loop_command": (1,)}, "loop_command must name a program"),
    ],
)
def test_the_route_keys_are_checked(fields: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        PrAutomationFallbackConfig(**fields)
