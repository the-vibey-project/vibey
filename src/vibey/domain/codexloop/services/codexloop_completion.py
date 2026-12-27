# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import assert_never

from vibey.domain.codexloop.models.auth_failed import AuthFailed
from vibey.domain.codexloop.models.available import Available
from vibey.domain.codexloop.models.blocked import Blocked
from vibey.domain.codexloop.models.continue_model import ContinueModel
from vibey.domain.codexloop.models.done import Done
from vibey.domain.codexloop.models.quota_exhausted import QuotaExhausted
from vibey.domain.codexloop.models.throttle_exhausted import ThrottleExhausted
from vibey.domain.codexloop.models.transient_backend_error import TransientBackendError
from vibey.domain.codexloop.models.window_exhausted import WindowExhausted
from vibey.domain.codexloop.services.codexloop_capacity import CodexloopCapacity
from vibey.domain.codexloop.services.interfaces.codexloop_completion_interface import (
    CodexloopCompletionInterface,
)


class CodexloopCompletion(CodexloopCompletionInterface):
    """Three-layer completion evaluation: structured output → marker → continue."""

    DEFAULT_DONE_MARKER = "CODEXLOOP_TASK_FULLY_COMPLETE"

    CompletionVerdict = Done | ContinueModel | Blocked

    @staticmethod
    def _is_available(capacity: CodexloopCapacity.CapacityState) -> bool:
        match capacity:
            case Available():
                return True
            case (
                ThrottleExhausted()
                | WindowExhausted()
                | QuotaExhausted()
                | AuthFailed()
                | TransientBackendError()
            ):
                return False
            case _:  # pragma: no cover — match is exhaustive over CapacityState
                assert_never(capacity)

    @staticmethod
    def _parse_structured(value: object | None) -> Mapping[str, object] | None:
        if value is None:
            return None
        if isinstance(value, Mapping):
            return value
        if isinstance(value, str):
            try:
                loaded = json.loads(value)
            except json.JSONDecodeError:
                return None
            if isinstance(loaded, Mapping):
                return loaded
            return None
        return None

    @staticmethod
    def _verdict_from_structured(
        parsed: Mapping[str, object],
    ) -> CodexloopCompletion.CompletionVerdict | None:
        blocked_on = parsed.get("blocked_on")
        if blocked_on:
            return Blocked(reason=str(blocked_on))

        remaining = CodexloopCompletion._remaining_from(parsed)
        complete = parsed.get("complete")
        if complete is True:
            if not remaining:
                return Done()
            return ContinueModel(remaining=remaining)
        if complete is False:
            return ContinueModel(remaining=remaining)
        return None

    @staticmethod
    def _remaining_from(parsed: Mapping[str, object] | None) -> list[str]:
        if parsed is None:
            return []
        raw = parsed.get("remaining_work")
        if not isinstance(raw, list):
            return []
        return [str(item) for item in raw]

    @staticmethod
    def _marker_on_own_line(message: str | None, done_marker: str) -> bool:
        if message is None:
            return False
        return any(line.strip() == done_marker for line in message.splitlines())
