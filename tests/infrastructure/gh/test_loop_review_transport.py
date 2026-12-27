# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The review route through sovereignloop (vibey#611), against a scripted `vibey loop ask`."""

from __future__ import annotations

import json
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
from vibey.infrastructure.gh.services.loop_review_transport import LoopReviewTransport
from vibey.infrastructure.gh.services.subprocess_loop_ask_runner import SubprocessLoopAskRunner

PAYLOAD: dict[str, Any] = {
    "model": "gpt-oss:20b",
    "messages": [{"role": "system", "content": "sys"}, {"role": "user", "content": "usr"}],
    "format": {"type": "object"},
}
REPLY = {"answer": {"ok": True}, "seat": "s1", "run_id": "r1"}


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
    def __init__(self, returncode: int = 0, stdout: str = "", stderr: str = "") -> None:
        self._done = (returncode, stdout, stderr)
        self.calls: list[tuple[list[str], int]] = []
        self.files: list[str] = []

    def run(self, argv: Sequence[str], *, timeout: int) -> subprocess.CompletedProcess[str]:
        self.calls.append((list(argv), timeout))
        for flag in ("--system-file", "--user-file", "--schema-file"):
            self.files.append(Path(argv[argv.index(flag) + 1]).read_text(encoding="utf-8"))
        return subprocess.CompletedProcess(list(argv), *self._done)


def ask(runner: Runner, **kwargs: Any) -> Any:
    sizer = kwargs.pop("sizer", Sizer())
    return LoopReviewTransport(runner=runner).ask(
        PAYLOAD, sizer=sizer, timeout=600, what="diff", shown_chars=3, **kwargs
    )


def test_it_runs_the_declared_command_and_labels_the_seat() -> None:
    runner = Runner(stdout=json.dumps(REPLY))
    answer = ask(runner)
    [(argv, timeout)] = runner.calls
    assert argv[:5] == ["vibey", "loop", "ask", "--model", "gpt-oss:20b"]
    assert argv[-4:] == ["--num-ctx", "8192", "--timeout", "600"]
    assert timeout == 660
    assert runner.files == ["sys", "usr", '{"type": "object"}']
    assert answer.verdict == {"ok": True}
    assert answer.route == "sovereignloop"
    assert answer.detail == "sovereignloop seat s1 (gpt-oss:20b), run r1"
    transport = LoopReviewTransport()
    assert isinstance(transport, LoopReviewTransportInterface)
    assert transport.route == "sovereignloop"


def test_a_deadline_shortens_the_wait() -> None:
    runner = Runner(stdout=json.dumps(REPLY))
    ask(runner, deadline=Deadline())
    assert runner.calls[0][0][-1] == "30"
    assert runner.calls[0][1] == 90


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
        (Runner(stdout=json.dumps({"answer": {}})), KeyError, "seat"),
        (Runner(stdout=json.dumps({"answer": []})), TypeError, "got list"),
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
