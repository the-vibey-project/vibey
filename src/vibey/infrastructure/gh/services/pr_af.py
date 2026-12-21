# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from vibey.infrastructure.gh.services.interfaces.pr_af_interface import PrAfInterface


class PrAf(PrAfInterface):
    """Ask Agent-Field `pr-af` for a review, and read the verdict its own gate produced.

    pr-af runs as an AgentField node behind a control plane. A review is one async execution:
    POST the pull request's URL, then poll the execution's details until it settles. The
    result is a `ReviewResult` whose `summary.blocking_count` is the only blocking signal --
    pr-af's merge gate decides whether a finding must be fixed before merge, and severity is
    only its badness label. A budget that ran out is not a verdict: the review stopped early,
    so the gate falls back rather than treating a partial pass as a pass.

    The workflow needs this as one value (`passed`), but it also needs the reason when there
    is none. `PrAfVerdict` carries both; `PrAfCommand` writes them to `$GITHUB_OUTPUT` and a
    human-readable table to `$GITHUB_STEP_SUMMARY`. Every failure to produce a verdict exits
    0 with `passed=` empty: a reviewer that could not run is a reported gap, not a red job
    that hides the reason in a traceback. Only a missing pull request URL refuses to run.
    """

    Transport = Callable[[urllib.request.Request, float], Any]

    _SUCCEEDED = frozenset({"succeeded", "success", "completed"})

    _FAILED = frozenset({"failed", "cancelled", "canceled", "error", "timed_out", "timeout"})

    _EMPTY_INTAKE = re.compile(r"validation errors? for IntakeResult.*input_value=\{\}", re.DOTALL)

    _RETRYABLE = frozenset({404, 409, 425, 429, 500, 502, 503, 504})

    @staticmethod
    def _urlopen(request: urllib.request.Request, timeout: float) -> Any:
        return urllib.request.urlopen(request, timeout=timeout)  # nosec B310 - the pr-af server URL is operator-declared http(s)

    @staticmethod
    def _as_int(value: object, default: int = 0) -> int:
        if isinstance(value, bool):
            return default
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            return int(value)
        if isinstance(value, str):
            try:
                return int(value)
            except ValueError:
                return default
        return default

    @staticmethod
    def _as_float(value: object, default: float = 0.0) -> float:
        if isinstance(value, bool):
            return default
        if isinstance(value, int | float):
            return float(value)
        if isinstance(value, str):
            try:
                return float(value)
            except ValueError:
                return default
        return default

    @staticmethod
    def _status(value: object) -> str:
        """The execution's status, from the top level or one `execution` wrapper."""
        if not isinstance(value, Mapping):
            return ""
        status = value.get("status")
        if isinstance(status, str):
            return status.lower()
        nested = value.get("execution")
        return PrAf._status(nested) if isinstance(nested, Mapping) else ""

    @staticmethod
    def _find_result(value: object) -> dict[str, Any] | None:
        """The first `ReviewResult` anywhere in an execution-details document.

        The endpoint has carried the result at the top level, under `result` and under
        `output`, and as a JSON string inside one of those. Searching by shape, not by a path,
        keeps a control-plane upgrade from silently turning every review into "no verdict".
        """
        if isinstance(value, str):
            text = value.strip()
            if not text or text[0] not in "[{":
                return None
            try:
                parsed = json.loads(text)
            except (json.JSONDecodeError, TypeError):
                return None
            return PrAf._find_result(parsed)
        if isinstance(value, Mapping):
            if "review" in value and "summary" in value:
                return dict(value)
            for child in value.values():
                found = PrAf._find_result(child)
                if found is not None:
                    return found
            return None
        if isinstance(value, list | tuple):
            for child in value:
                found = PrAf._find_result(child)
                if found is not None:
                    return found
        return None

    @staticmethod
    def _truthy(value: object) -> bool:
        return isinstance(value, str) and value.strip().lower() in ("1", "true", "yes", "on")
