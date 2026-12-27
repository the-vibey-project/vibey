# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Waiting` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.models.progress_wait_config import ProgressWaitConfig
    from vibey.domain.claudeloop.models.wait_policy_config import WaitPolicyConfig


@runtime_checkable
class WaitingInterface(Protocol):
    @classmethod
    def default_wait_policy_config(cls) -> WaitPolicyConfig: ...

    @staticmethod
    def next_probe_instant(
        state: Any,
        *,
        now: datetime,
        started_waiting_at: datetime,
        probe_count: int,
        config: WaitPolicyConfig | None = ...,
    ) -> datetime:
        """Compute the next instant a probe should run. Never returns an instant in the past relative to `now`, and — when `config.max_wait` is set — never proposes an instant beyond `started_waiting_at + config.max_wait` (callers must treat that as "give up", not "wait longer")."""
        ...

    @staticmethod
    def wait_exceeded(
        *, started_waiting_at: datetime, now: datetime, config: WaitPolicyConfig
    ) -> bool:
        """Whether the configured max_wait budget has been consumed and the run loop should give up rather than schedule another probe."""
        ...

    @classmethod
    def default_progress_wait_config(cls) -> ProgressWaitConfig: ...

    @staticmethod
    def is_wait_only_remaining_work(remaining_work: tuple[str, ...]) -> bool:
        """True when every remaining_work item looks like wait/poll language (or empty)."""
        ...

    @staticmethod
    def next_progress_wait_instant(
        *, now: datetime, streak: int, config: ProgressWaitConfig | None = ...
    ) -> datetime:
        """Exponential backoff between wait-only Continues with an unchanged tree."""
        ...
