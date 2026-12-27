# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from vibey.infrastructure.gh.models.model_busy import ModelBusy
from vibey.infrastructure.gh.models.review_refused import ReviewRefused
from vibey.infrastructure.gh.services.interfaces.ollama_client_interface import (
    OllamaClientInterface,
)
from vibey.infrastructure.gh.services.interfaces.request_log_interface import RequestLogInterface
from vibey.infrastructure.gh.services.interfaces.slot_wait_interface import SlotWaitInterface
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome
from vibey.infrastructure.gh.services.review_timings import ReviewTimings


class SlotWait(SlotWaitInterface):
    """Waits, bounded, for the model to come free before a review request is sent to it.

    The host serves one request at a time (`n_slots = 1` in every load its Ollama logged)
    and other clients use it too. A request sent while another is running queues inside the
    runner, and its timeout runs while it waits: on 2026-09-30 a review sat ~10 minutes
    behind another client's 14m45s request, was cut off seconds into reading its own prompt,
    and was reported as `model_timeout` -- the same words as a model too slow for its input.

    So a one-token request goes first, for the same model at the same `num_ctx` the review
    will ask for -- a different window would make the runner reload the model, so asking
    for the same one also leaves it loaded the way the review needs it. The review is sent
    once that answers. A runner that does not answer `/api/version` is unreachable (a
    transport failure, retried as one); one that answers it but not the probe within
    `seconds` is busy (`ModelBusy`, retried); one that refuses the probe is refused. The
    probe speaks through the family's `vibey.infrastructure.gh.services.ollama_client.OllamaClient`, injectable for tests.
    With `log`, each probe is recorded there as a `slot_probe` entry -- how long it took,
    how it ended, and Ollama's counters when it answered (the time to load the model among
    them) -- which changes nothing it decides.
    """

    def __init__(
        self,
        seconds: int = 0,
        *,
        client: Callable[[str], OllamaClientInterface] | None = None,
        clock: Callable[[], float] = time.monotonic,
        log: RequestLogInterface | None = None,
    ) -> None:
        if type(seconds) is not int or seconds < 0:
            raise ValueError("slot_wait_seconds must be a whole number, never negative")
        self._seconds = seconds
        self._client = client
        self._clock = clock
        self._log = log

    @property
    def seconds(self) -> int:
        return self._seconds

    def _connect(self, base_url: str) -> OllamaClientInterface:
        if self._client is not None:
            return self._client(base_url)
        from vibey.infrastructure.gh.services.ollama_client import OllamaClient

        return OllamaClient(base_url)

    def wait(self, base_url: str, model: str, num_ctx: int) -> float:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        if self._seconds <= 0:
            return 0.0
        # The same refusal `_post` makes, for the same reason: a base URL is operator
        # configuration, and a typo must not read a local file as if it were a model.
        if urllib.parse.urlsplit(base_url).scheme not in ("http", "https"):
            raise ValueError(f"refusing a non-HTTP model endpoint: {base_url!r}")
        entry = (
            None
            if self._log is None
            else self._log.open(
                ReviewTimings.SLOT_PROBE,
                num_ctx=num_ctx,
                num_predict=1,
                deadline_seconds=self._seconds,
            )
        )
        # How the probe ended, for its entry: set before every way out of the `try`, and
        # `unknown` for anything that escapes it unnamed.
        code: str | None = ReviewOutcome.UNKNOWN
        body: Mapping[str, Any] | None = None
        try:
            client = self._connect(base_url)
            if not client.version():
                code = ReviewOutcome.MODEL_UNREACHABLE
                raise urllib.error.URLError(f"the model server at {base_url} did not answer")
            probe = {
                "model": model,
                "messages": [{"role": "user", "content": LocalReview.SLOT_PROBE_PROMPT}],
                "stream": False,
                "options": {"num_ctx": num_ctx, "num_predict": 1, "temperature": 0},
            }
            started = self._clock()
            status, said_back = client.chat(probe, timeout_s=self._seconds)
            waited = self._clock() - started
            if status == 200:
                code, body = None, said_back
                return waited
            if status == 0:
                # Nothing answered. After the whole wait, the runner was there (it answered
                # /api/version) and was serving something else; before it, the connection
                # failed, which is the runner going away -- a transport failure. The second
                # of grace is the clock's, not a judgement.
                if waited + 1 >= self._seconds:
                    code = ReviewOutcome.MODEL_BUSY
                    raise ModelBusy(
                        f"the local model did not come free within slot_wait_seconds"
                        f" ({self._seconds}s): its server answered, but a one-token request"
                        " queued behind other work the whole time, so the review was never"
                        " sent"
                    )
                code = ReviewOutcome.MODEL_UNREACHABLE
                raise urllib.error.URLError(
                    f"the model server stopped answering {waited:.0f}s into a one-token request"
                )
            code = ReviewOutcome.MODEL_REFUSED
            said = str(said_back.get("error") or "no reason given")[:500]
            raise ReviewRefused(
                f"the model server refused a one-token request for {model} (HTTP {status}): {said}",
                code=ReviewOutcome.MODEL_REFUSED,
            )
        finally:
            if self._log is not None and entry is not None:
                self._log.close(
                    entry,
                    code=code,
                    answered=body is not None,
                    ollama=self._log.figures(body),
                )
