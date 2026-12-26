# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence

from vibey.infrastructure.gh.models.review_answer import ReviewAnswer
from vibey.infrastructure.gh.services.interfaces.context_sizer_interface import (
    ContextSizerInterface,
)
from vibey.infrastructure.gh.services.interfaces.local_reviewer_interface import (
    LocalReviewerInterface,
)
from vibey.infrastructure.gh.services.interfaces.request_deadline_interface import (
    RequestDeadlineInterface,
)
from vibey.infrastructure.gh.services.interfaces.request_log_interface import RequestLogInterface
from vibey.infrastructure.gh.services.interfaces.review_transport_interface import (
    ReviewTransportInterface,
)
from vibey.infrastructure.gh.services.interfaces.slot_wait_interface import SlotWaitInterface
from vibey.infrastructure.gh.services.interfaces.whole_review_interface import WholeReviewInterface
from vibey.infrastructure.gh.services.local_review import LocalReview


class LocalReviewer(LocalReviewerInterface):
    """Asks the local model for a review or a triage through whichever route it is given."""

    def __init__(
        self,
        transport: ReviewTransportInterface,
        *,
        sizer: ContextSizerInterface | None = None,
    ) -> None:
        self._transport = transport
        self._sizer = sizer or LocalReview.CONTEXT_SIZER

    def review(
        self,
        diff: str,
        *,
        model: str,
        max_chars: int,
        timeout: int,
        whole: WholeReviewInterface | None = None,
        documents: Mapping[str, str] | None = None,
        cut: Sequence[str] = (),
        dropped: Sequence[str] = (),
        think: str = "",
        part: tuple[int, int] | None = None,
        sources: Mapping[str, str] | None = None,
        sources_cut: Sequence[str] = (),
        sources_dropped: Sequence[str] = (),
        deadline: RequestDeadlineInterface | None = None,
        slot: SlotWaitInterface | None = None,
        log: RequestLogInterface | None = None,
    ) -> ReviewAnswer:
        payload = LocalReview.review_payload(
            model,
            diff,
            max_chars,
            whole=whole,
            documents=documents,
            cut=cut,
            dropped=dropped,
            think=think,
            part=part,
            sources=sources,
            sources_cut=sources_cut,
            sources_dropped=sources_dropped,
        )
        return self._transport.ask(
            payload,
            sizer=self._sizer,
            timeout=timeout,
            what="diff",
            shown_chars=len(diff),
            deadline=deadline,
            slot=slot,
            log=log,
        )

    def triage(
        self, issue_text: str, *, model: str, max_chars: int, timeout: int, think: str = ""
    ) -> ReviewAnswer:
        return self._transport.ask(
            LocalReview.triage_payload(model, issue_text, max_chars, think=think),
            sizer=self._sizer,
            timeout=timeout,
            what="issue",
            shown_chars=min(len(issue_text), max_chars),
        )
