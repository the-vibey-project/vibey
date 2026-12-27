# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import json
import secrets
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.models.review_answer import ReviewAnswer
from vibey.infrastructure.gh.models.review_refused import ReviewRefused
from vibey.infrastructure.gh.services.interfaces.context_sizer_interface import (
    ContextSizerInterface,
)
from vibey.infrastructure.gh.services.interfaces.loop_ask_runner_interface import (
    LoopAskRunnerInterface,
)
from vibey.infrastructure.gh.services.interfaces.loop_review_transport_interface import (
    LoopReviewTransportInterface,
)
from vibey.infrastructure.gh.services.interfaces.request_deadline_interface import (
    RequestDeadlineInterface,
)
from vibey.infrastructure.gh.services.interfaces.request_log_interface import RequestLogInterface
from vibey.infrastructure.gh.services.interfaces.slot_wait_interface import SlotWaitInterface
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome
from vibey.infrastructure.gh.services.subprocess_loop_ask_runner import SubprocessLoopAskRunner


class LoopReviewTransport(LoopReviewTransportInterface):
    """Submits the question to sovereignloop through `vibey loop ask` (sub-doctrine 8.c).

    vibey-gh talks to no broker: it runs the family's command line. The loop queues the run,
    so `slot` has nothing to wait for and `log` sees no HTTP request here.
    """

    ROUTE = "sovereignloop"
    #: The runner's exit when the model server refused the request (EX_DATAERR).
    EXIT_MODEL_REFUSED = 65
    #: How long `vibey loop ask --check` may take to say whether anything can answer.
    CHECK_SECONDS = 30
    DEFAULT_COMMAND: tuple[str, ...] = ("vibey", "loop", "ask")

    def __init__(
        self,
        *,
        command: Sequence[str] = DEFAULT_COMMAND,
        runner: LoopAskRunnerInterface | None = None,
        grace_seconds: int = 60,
    ) -> None:
        if not command:
            raise ValueError("the loop command must name a program")
        self._command = tuple(command)
        self._runner = runner or SubprocessLoopAskRunner()
        self._grace_seconds = grace_seconds

    @property
    def route(self) -> str:
        return self.ROUTE

    def unavailable_reason(self, model: str) -> str | None:
        """Why nothing on the loop can answer for `model`, or None when something can."""
        argv = [*self._command, "--check", "--model", model]
        try:
            done = self._runner.run(argv, timeout=self.CHECK_SECONDS)
        except OSError as error:  # `TimeoutError` included
            return str(error)
        if done.returncode == 0:
            return None
        return done.stderr.strip()[:500] or f"loop ask --check exited {done.returncode}"

    def ask(
        self,
        payload: dict[str, Any],
        *,
        sizer: ContextSizerInterface,
        timeout: int,
        what: str,
        shown_chars: int,
        deadline: RequestDeadlineInterface | None = None,
        slot: SlotWaitInterface | None = None,
        log: RequestLogInterface | None = None,
    ) -> ReviewAnswer:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        # Sealed exactly as the direct route seals it, and its reply read by the same
        # guards, so no route accepts a verdict about part of a prompt.
        sized = LocalReview.sized_chat()
        codes = (secrets.token_hex(sized.code_bytes), secrets.token_hex(sized.code_bytes))
        sealed = sized.seal(payload, *codes)
        system, user = (message["content"] for message in sealed["messages"])
        schema, model = sealed["format"], sealed["model"]
        total = len(system) + len(user) + len(json.dumps(schema))
        # Never send what would be cut: the same refusal the direct route makes.
        if not sizer.fits(total):
            raise ReviewRefused(
                f"the {what} (~{sizer.tokens(shown_chars)} tokens) exceeds the sovereign"
                f" model's window ({sizer.window} tokens) once its instructions and the"
                f" {sizer.reserve}-token reasoning reserve are counted",
                code=ReviewOutcome.DIFF_EXCEEDS_WINDOW,
            )
        if deadline is not None:
            timeout = min(timeout, deadline.seconds(sizer.tokens(total), sizer.reserve))
        num_ctx = sizer.num_ctx(total)
        options: list[str] = []
        if sizer.reserve > 0:
            options += ["--num-predict", str(sizer.reserve)]
        if sealed.get("think"):
            options += ["--think", str(sealed["think"])]
        with tempfile.TemporaryDirectory(prefix="vibey-gh-ask-") as folder:
            files = {
                "system.txt": system,
                "user.txt": user,
                "schema.json": json.dumps(schema),
            }
            for name, text in files.items():
                (Path(folder) / name).write_text(text, encoding="utf-8")
            done = self._runner.run(
                [
                    *self._command,
                    "--model",
                    model,
                    "--system-file",
                    str(Path(folder) / "system.txt"),
                    "--user-file",
                    str(Path(folder) / "user.txt"),
                    "--schema-file",
                    str(Path(folder) / "schema.json"),
                    "--num-ctx",
                    str(num_ctx),
                    "--timeout",
                    str(timeout),
                    *options,
                ],
                # The child bounds its own wait; the grace lets it report instead of dying.
                timeout=timeout + self._grace_seconds,
            )
        if done.returncode == self.EXIT_MODEL_REFUSED:
            raise ReviewRefused(
                f"the model server refused the request: {done.stderr.strip()[:500]}",
                code=ReviewOutcome.MODEL_REFUSED,
            )
        if done.returncode != 0:
            raise OSError(
                f"{self._command[0]} loop ask exited {done.returncode}: {done.stderr.strip()[:500]}"
            )
        reply = json.loads(done.stdout)
        body = reply["response"]
        if not isinstance(body, dict):
            raise TypeError(f"expected a JSON object, got {type(body).__name__}")
        verdict = sized.answer(body, num_ctx=num_ctx, reserve=sizer.reserve, codes=codes)
        where = f"sovereignloop seat {reply['seat']} ({model}), run {reply['run_id']}"
        print(f"route: {where}", file=sys.stderr)
        return ReviewAnswer(verdict, self.ROUTE, where)
