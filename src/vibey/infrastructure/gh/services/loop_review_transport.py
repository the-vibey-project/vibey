# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import json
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
        system, user = (message["content"] for message in payload["messages"])
        schema, model = payload["format"], payload["model"]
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
                    str(sizer.num_ctx(total)),
                    "--timeout",
                    str(timeout),
                ],
                # The child bounds its own wait; the grace lets it report instead of dying.
                timeout=timeout + self._grace_seconds,
            )
        if done.returncode != 0:
            raise OSError(
                f"{self._command[0]} loop ask exited {done.returncode}: {done.stderr.strip()[:500]}"
            )
        reply = json.loads(done.stdout)
        answer = reply["answer"]
        if not isinstance(answer, dict):
            raise TypeError(f"expected a JSON object, got {type(answer).__name__}")
        where = f"sovereignloop seat {reply['seat']} ({model}), run {reply['run_id']}"
        return ReviewAnswer(answer, self.ROUTE, where)
