# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.review_answer import ReviewAnswer
    from vibey.infrastructure.gh.services.interfaces.context_sizer_interface import (
        ContextSizerInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.request_deadline_interface import (
        RequestDeadlineInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.request_log_interface import (
        RequestLogInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.slot_wait_interface import SlotWaitInterface


@runtime_checkable
class ReviewTransportInterface(Protocol):
    """One route to a model for a review or triage request.

    The seam is above `SizedChat`, so a route takes the built payload with what sizes it.
    It raises what `review()` and `triage()` already catch: `ReviewRefused` for a refusal,
    `OSError` or `TimeoutError` when the model cannot be reached, and
    `json.JSONDecodeError`, `KeyError` or `TypeError` for an unusable reply."""

    @property
    def route(self) -> str: ...

    def ask(
        self,
        payload: dict[str, Any],
        *,
        sizer: ContextSizerInterface,
        timeout: int,
        what: str,
        shown_chars: int,
        deadline: RequestDeadlineInterface | None = ...,
        slot: SlotWaitInterface | None = ...,
        log: RequestLogInterface | None = ...,
    ) -> ReviewAnswer: ...
