# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.review_answer import ReviewAnswer
    from vibey.infrastructure.gh.services.interfaces.request_deadline_interface import (
        RequestDeadlineInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.request_log_interface import (
        RequestLogInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.slot_wait_interface import SlotWaitInterface
    from vibey.infrastructure.gh.services.interfaces.whole_review_interface import (
        WholeReviewInterface,
    )


@runtime_checkable
class LocalReviewerInterface(Protocol):
    """Builds a review or triage request and asks it through a transport."""

    def review(
        self,
        diff: str,
        *,
        model: str,
        max_chars: int,
        timeout: int,
        whole: WholeReviewInterface | None = ...,
        documents: Mapping[str, str] | None = ...,
        cut: Sequence[str] = ...,
        dropped: Sequence[str] = ...,
        think: str = ...,
        part: tuple[int, int] | None = ...,
        sources: Mapping[str, str] | None = ...,
        sources_cut: Sequence[str] = ...,
        sources_dropped: Sequence[str] = ...,
        deadline: RequestDeadlineInterface | None = ...,
        slot: SlotWaitInterface | None = ...,
        log: RequestLogInterface | None = ...,
    ) -> ReviewAnswer:
        """`LocalReview.call_ollama`, with the route that answered."""
        ...

    def triage(
        self, issue_text: str, *, model: str, max_chars: int, timeout: int, think: str = ...
    ) -> ReviewAnswer:
        """`LocalReview.call_ollama_triage`, with the route that answered."""
        ...
