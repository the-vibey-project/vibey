# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any, cast

from vibey.infrastructure.gh.models.pr_af_verdict import PrAfVerdict
from vibey.infrastructure.gh.services.interfaces.pr_af_client_interface import PrAfClientInterface
from vibey.infrastructure.gh.services.pr_af import PrAf


class PrAfClient(PrAfClientInterface):
    """One control plane, one execution at a time, with every wait bounded."""

    def __init__(
        self,
        server: str,
        *,
        transport: PrAf.Transport = PrAf._urlopen,
        poll_seconds: float = 30,
        request_timeout: float = 60,
        startup_seconds: float = 300,
        timeout_seconds: float = 7200,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.server = server.rstrip("/")
        self._transport = transport
        self._poll_seconds = poll_seconds
        self._request_timeout = request_timeout
        self._startup_seconds = startup_seconds
        self._timeout_seconds = timeout_seconds
        self._sleep = sleep
        self._clock = clock

    def review(
        self,
        pr_url: str,
        *,
        depth: str,
        dry_run: bool,
        max_cost_usd: float,
        max_duration_seconds: int,
    ) -> PrAfVerdict:
        started = self._clock()
        execution_id = self._dispatch(
            {
                "input": {
                    "pr_url": pr_url,
                    "depth": depth,
                    "dry_run": dry_run,
                    "max_cost_usd": max_cost_usd,
                    "max_duration_seconds": max_duration_seconds,
                }
            },
            started,
        )
        if execution_id is None:
            return PrAfVerdict(
                None, reason="pr-af did not accept the review request; see the job log"
            )
        return self._wait(execution_id, started)

    def _dispatch(self, payload: Mapping[str, Any], started: float) -> str | None:
        body = json.dumps(payload).encode("utf-8")
        deadline = min(started + self._startup_seconds, started + self._timeout_seconds)
        last = "no answer"
        while True:
            request = urllib.request.Request(
                f"{self.server}/api/v1/execute/async/pr-af.review",
                data=body,
                headers={"Content-Type": "application/json"},
            )
            try:
                document = self._json(request)
            except urllib.error.HTTPError as exc:
                last = f"HTTP {exc.code} from the control plane"
                if exc.code not in PrAf._RETRYABLE or self._clock() >= deadline:
                    print(f"pr-af: {last}", file=sys.stderr)
                    return None
            except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
                last = f"the control plane could not be reached: {exc}"
                if self._clock() >= deadline:
                    print(f"pr-af: {last}", file=sys.stderr)
                    return None
            else:
                execution_id = (
                    document.get("execution_id") if isinstance(document, Mapping) else None
                )
                if isinstance(execution_id, str) and execution_id:
                    print(f"pr-af: dispatched execution {execution_id}", file=sys.stderr)
                    return execution_id
                last = "the control plane returned no execution_id"
                if self._clock() >= deadline:
                    print(f"pr-af: {last}", file=sys.stderr)
                    return None
            remaining = deadline - self._clock()
            self._sleep(min(self._poll_seconds, max(0.0, remaining)))

    def _wait(self, execution_id: str, started: float) -> PrAfVerdict:
        deadline = started + self._timeout_seconds
        last = "the execution did not settle"
        while True:
            remaining = deadline - self._clock()
            if remaining <= 0:
                return PrAfVerdict(None, reason=f"pr-af produced no verdict: {last}")
            self._sleep(min(self._poll_seconds, remaining))
            request = urllib.request.Request(
                f"{self.server}/api/ui/v1/executions/{execution_id}/details"
            )
            try:
                document = self._json(request)
            except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
                last = f"the execution details could not be read: {exc}"
                continue
            status = PrAf._status(document)
            if status in PrAf._SUCCEEDED:
                result = PrAf._find_result(document)
                if result is None:
                    return PrAfVerdict(
                        None,
                        reason=(
                            "pr-af finished, but its execution details carried no review result"
                        ),
                    )
                return PrAfVerdict.from_result(result)
            if status in PrAf._FAILED:
                # `_status` only returns a status from a mapping, so the document is one.
                error = cast(Mapping[str, Any], document).get("error") or cast(
                    Mapping[str, Any], document
                ).get("error_message")
                detail = f": {error}" if isinstance(error, str) and error else ""
                return PrAfVerdict(None, reason=f"pr-af ended '{status}' without a verdict{detail}")
            last = f"the execution was still '{status or 'unknown'}'"

    def _json(self, request: urllib.request.Request) -> Any:
        with self._transport(request, self._request_timeout) as response:
            return json.loads(response.read().decode("utf-8"))
