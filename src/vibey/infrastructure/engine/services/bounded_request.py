# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import threading
import urllib.request
from collections.abc import Callable
from typing import Any

from vibey.infrastructure.engine.models.answered import Answered
from vibey.infrastructure.engine.models.deadline_exceeded import DeadlineExceeded
from vibey.infrastructure.engine.services.interfaces.bounded_request_interface import (
    BoundedRequestInterface,
)


class BoundedRequest(BoundedRequestInterface):
    """Declared by `interfaces/bounded_request_interface.py::BoundedRequestInterface`."""

    def __init__(self, opener: Callable[..., Any]) -> None:
        self._opener = opener

    def fetch(self, request: urllib.request.Request, *, deadline: float, limit: int) -> Answered:
        """The answer, or the opener's own exception, or `DeadlineExceeded` after `deadline`
        seconds in all."""
        outcome: list[Answered | BaseException] = []

        def run() -> None:
            try:
                with self._opener(request, timeout=deadline) as response:
                    landed = getattr(response, "url", None) or request.full_url
                    outcome.append(Answered(response.read(limit), landed))
            except BaseException as exc:  # noqa: BLE001 - handed back to the caller as it was
                outcome.append(exc)

        worker = threading.Thread(target=run, name="vibey-search-request", daemon=True)
        worker.start()
        worker.join(deadline)
        if not outcome:
            # `AbortableOpenerInterface`, by its method: the interface module cannot be
            # imported here without a cycle (the search backends import this module).
            abort = getattr(self._opener, "abort", None)
            if callable(abort):
                abort(worker)  # the Thread itself: its ident may already be another's
            raise DeadlineExceeded(f"no complete answer within {deadline:g}s")
        result = outcome[0]
        if isinstance(result, BaseException):
            raise result
        return result
