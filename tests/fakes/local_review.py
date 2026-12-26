# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Drives the real `LocalReview` with its seams filled in, and nothing patched."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TextIO

from vibey.infrastructure.gh.services.local_review import LocalReview
from vibey.infrastructure.gh.services.slot_wait import SlotWait


class FreeSlot:
    """A model free the moment it is asked, or one that answers as `behaviour` says."""

    def __init__(self, behaviour: Callable[[int], float] | None = None, seconds: int = 1) -> None:
        self._behaviour = behaviour
        self._seconds = seconds

    @property
    def seconds(self) -> int:
        return self._seconds

    def wait(self, base_url: str, model: str, num_ctx: int) -> float:
        return 0.0 if self._behaviour is None else self._behaviour(num_ctx)


class LocalReviewHarness:
    """Set the seams a test cares about, then call `review` or `triage`. A request sent with
    no `opener` set is a test that forgot its model, and says so rather than dial one."""

    def __init__(self, *, slot: Callable[[int], float] | None = None) -> None:
        self.opener: Callable[..., Any] = self._unexpected
        self.slot_wait: Callable[..., Any] = lambda seconds, log=None: FreeSlot(slot, seconds)
        self.sleep: Callable[[float], None] | None = None
        self.stdin: TextIO | None = None

    @staticmethod
    def _unexpected(request: object, timeout: float | None = None) -> Any:
        raise AssertionError("no model was scripted for this request")

    def behave(self, behaviour: Callable[[int], float]) -> None:
        """Every slot wait from now answers as `behaviour(num_ctx)` says."""
        self.slot_wait = lambda seconds, log=None: FreeSlot(behaviour, seconds)

    def real_slot_wait(self, client: Callable[[str], Any]) -> None:
        """The production `SlotWait`, speaking to `client` rather than a server."""
        self.slot_wait = lambda seconds, log=None: SlotWait(seconds, client=client, log=log)

    def review(self, argv: list[str] | None = None, **seams: Any) -> int:
        given = {
            "opener": self.opener,
            "slot_wait": self.slot_wait,
            "sleep": self.sleep,
            "stdin": self.stdin,
        }
        return LocalReview.review(argv, **{**given, **seams})

    def triage(self, argv: list[str] | None = None) -> int:
        return LocalReview.triage(argv, opener=self.opener, stdin=self.stdin)
