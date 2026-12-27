# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The review route through sovereignloop (vibey#611), against a scripted `vibey loop ask`."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from vibey.infrastructure.gh.models.review_refused import ReviewRefused
from vibey.infrastructure.gh.services.interfaces.loop_review_transport_interface import (
    LoopReviewTransportInterface,
)
from vibey.infrastructure.gh.services.interfaces.subprocess_loop_ask_runner_interface import (
    SubprocessLoopAskRunnerInterface,
)
from vibey.infrastructure.gh.services.local_review import LocalReview
from vibey.infrastructure.gh.services.loop_review_transport import LoopReviewTransport
from vibey.infrastructure.gh.services.subprocess_loop_ask_runner import SubprocessLoopAskRunner

FIELD = LocalReview.CANARY_FIELD
PAYLOAD: dict[str, Any] = {
    "model": "gpt-oss:20b",
    "messages": [{"role": "system", "content": "sys"}, {"role": "user", "content": "usr"}],
    "format": {"type": "object"},
    "think": "low",
}


def reply(codes: str, **body: Any) -> dict[str, Any]:
    """A seat's reply that read the whole prompt, unless `body` says otherwise."""
    answer = {"ok": True, FIELD: codes}
    return {
        "response": {
            "message": {"content": json.dumps(answer)},
            "done_reason": "stop",
            "prompt_eval_count": 10,
            **body,
        },
        "seat": "s1",
        "run_id": "r1",
    }


class Sizer:
    window = 8192
    reserve = 100

    def __init__(self, *, fits: bool = True) -> None:
        self._fits = fits

    def tokens(self, chars: int) -> int:
        return chars

    def fits(self, prompt_chars: int) -> bool:
        return self._fits

    def room_chars(self, prompt_chars: int) -> int:
        return 0

    def num_ctx(self, prompt_chars: int) -> int:
        return 8192


class Deadline:
    floor_seconds = 30
    scaled = True

    def seconds(self, prompt_tokens: int, output_tokens: int) -> int:
        return 30

    def explain(self, prompt_tokens: int, output_tokens: int) -> str:
        return "30s"

    def basis(self, prompt_tokens: int, output_tokens: int) -> dict[str, Any]:
        return {}


class Runner:
    """A scripted `loop ask`. With no `stdout`, it answers as the model that read both check
    codes would."""

    def __init__(
        self, returncode: int = 0, stdout: str | None = None, stderr: str = "", **body: Any
    ) -> None:
        self._done = (returncode, stderr)
        self._stdout = stdout
        self._body = body
        self.calls: list[tuple[list[str], int]] = []
        self.files: list[str] = []

    def run(self, argv: Sequence[str], *, timeout: int) -> subprocess.CompletedProcess[str]:
        self.calls.append((list(argv), timeout))
        if "--system-file" in argv:
            for flag in ("--system-file", "--user-file", "--schema-file"):
                self.files.append(Path(argv[argv.index(flag) + 1]).read_text(encoding="utf-8"))
        codes = " ".join(re.findall(r"\b[0-9a-f]{8,}\b", " ".join(self.files[:2])))
        stdout = self._stdout
        if stdout is None:
            stdout = json.dumps(reply(codes, **self._body))
        return subprocess.CompletedProcess(list(argv), self._done[0], stdout, self._done[1])


def ask(runner: Runner, **kwargs: Any) -> Any:
    sizer = kwargs.pop("sizer", Sizer())
    return LoopReviewTransport(runner=runner).ask(
        PAYLOAD, sizer=sizer, timeout=600, what="diff", shown_chars=3, **kwargs
    )


def test_it_runs_the_declared_command_and_labels_the_seat() -> None:
    runner = Runner()
    answer = ask(runner)
    [(argv, timeout)] = runner.calls
    assert argv[:5] == ["vibey", "loop", "ask", "--model", "gpt-oss:20b"]
    assert argv[-8:] == [
        "--num-ctx",
        "8192",
        "--timeout",
        "600",
        "--num-predict",
        "100",
        "--think",
        "low",
    ]
    assert timeout == 660
    # Sealed as the direct route seals it: both check codes, and a field to echo them in.
    system, user, schema = runner.files
    assert system.endswith("sys") and len(system) > len("sys")
    assert user.startswith("usr") and len(user) > len("usr")
    assert FIELD in json.loads(schema)["required"]
    assert answer.verdict == {"ok": True}
    assert answer.route == "sovereignloop"
    assert answer.detail == "sovereignloop seat s1 (gpt-oss:20b), run r1"
    transport = LoopReviewTransport()
    assert isinstance(transport, LoopReviewTransportInterface)
    assert transport.route == "sovereignloop"


def test_a_deadline_shortens_the_wait() -> None:
    runner = Runner()
    ask(runner, deadline=Deadline())
    argv = runner.calls[0][0]
    assert argv[argv.index("--timeout") + 1] == "30"
    assert runner.calls[0][1] == 90


def test_an_unreserved_unthinking_request_names_neither() -> None:
    class Unreserved(Sizer):
        reserve = 0

    runner = Runner()
    payload = {key: value for key, value in PAYLOAD.items() if key != "think"}
    LoopReviewTransport(runner=runner).ask(
        payload, sizer=Unreserved(), timeout=600, what="diff", shown_chars=3
    )
    argv = runner.calls[0][0]
    assert "--num-predict" not in argv and "--think" not in argv


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({"prompt_eval_count": None}, "did not report prompt_eval_count"),
        ({"done_reason": "length"}, "ran out of room"),
        ({"message": {"content": '{"ok": true}'}}, "did not echo both"),
    ],
)
def test_a_reply_about_part_of_the_prompt_is_refused_as_the_direct_route_refuses_it(
    body: dict[str, Any], message: str
) -> None:
    with pytest.raises(ReviewRefused, match=message):
        ask(Runner(**body))


def test_a_refusal_by_the_model_server_is_not_a_transport_failure() -> None:
    with pytest.raises(ReviewRefused, match="HTTP 400") as refused:
        ask(Runner(returncode=65, stderr="HTTP 400: too long"))
    assert refused.value.code == "model_refused"


@pytest.mark.parametrize(
    ("runner", "reason"),
    [
        (Runner(), None),
        (Runner(returncode=69, stderr="no seat is consuming\n"), "no seat is consuming"),
        (Runner(returncode=2), "loop ask --check exited 2"),
    ],
)
def test_the_check_says_why_nothing_can_answer(runner: Runner, reason: str | None) -> None:
    assert LoopReviewTransport(runner=runner).unavailable_reason("m") == reason
    assert runner.calls == [(["vibey", "loop", "ask", "--check", "--model", "m"], 30)]


@pytest.mark.parametrize("error", [OSError("no such program"), TimeoutError("too slow")])
def test_a_check_that_cannot_run_is_a_reason_not_a_crash(error: OSError) -> None:
    class Failing(Runner):
        def run(self, argv: Sequence[str], *, timeout: int) -> subprocess.CompletedProcess[str]:
            raise error

    assert LoopReviewTransport(runner=Failing()).unavailable_reason("m") == str(error)


def test_what_would_not_fit_is_refused_before_anything_runs() -> None:
    runner = Runner()
    with pytest.raises(ReviewRefused, match="exceeds the sovereign model's window"):
        ask(runner, sizer=Sizer(fits=False))
    assert runner.calls == []


@pytest.mark.parametrize(
    ("runner", "error", "message"),
    [
        (Runner(returncode=2, stderr="no broker"), OSError, "exited 2: no broker"),
        (Runner(stdout="not json"), json.JSONDecodeError, "Expecting value"),
        (Runner(stdout=json.dumps({})), KeyError, "response"),
        (Runner(stdout=json.dumps({"response": []})), TypeError, "got list"),
    ],
)
def test_an_unusable_reply_raises_what_review_already_catches(
    runner: Runner, error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        ask(runner)


def test_an_empty_command_is_refused() -> None:
    with pytest.raises(ValueError, match="must name a program"):
        LoopReviewTransport(command=())


def test_the_subprocess_runner_returns_the_exit_and_bounds_the_wait() -> None:
    runner = SubprocessLoopAskRunner()
    assert isinstance(runner, SubprocessLoopAskRunnerInterface)
    assert runner.run([sys.executable, "-c", "print(1)"], timeout=30).stdout == "1\n"
    with pytest.raises(TimeoutError, match="did not answer within 0s"):
        runner.run([sys.executable, "-c", "import time; time.sleep(5)"], timeout=0)
