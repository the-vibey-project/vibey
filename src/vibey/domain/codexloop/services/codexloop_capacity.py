# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import assert_never

from vibey.domain.codexloop.models.auth_failed import AuthFailed
from vibey.domain.codexloop.models.available import Available
from vibey.domain.codexloop.models.quota_exhausted import QuotaExhausted
from vibey.domain.codexloop.models.throttle_exhausted import ThrottleExhausted
from vibey.domain.codexloop.models.transient_backend_error import TransientBackendError
from vibey.domain.codexloop.models.window_exhausted import WindowExhausted
from vibey.domain.codexloop.services.interfaces.codexloop_capacity_interface import (
    CodexloopCapacityInterface,
)


class CodexloopCapacity(CodexloopCapacityInterface):
    """Capacity value objects and waitability for plan windows / rate limits."""

    CapacityState = (
        Available
        | ThrottleExhausted
        | WindowExhausted
        | QuotaExhausted
        | AuthFailed
        | TransientBackendError
    )

    @staticmethod
    def is_waitable(state: CodexloopCapacity.CapacityState) -> bool:
        """Return False only for billing walls and auth failures."""
        match state:
            case QuotaExhausted() | AuthFailed():
                return False
            case Available() | ThrottleExhausted() | WindowExhausted() | TransientBackendError():
                return True
            case _:  # pragma: no cover — match is exhaustive over CapacityState
                assert_never(state)
