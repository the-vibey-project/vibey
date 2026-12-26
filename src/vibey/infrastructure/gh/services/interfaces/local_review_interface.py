# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LocalReview` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, TextIO, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.added_hunk_splitter_interface import (
        AddedHunkSplitterInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.context_sizer_interface import (
        ContextSizerInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.diff_chunker_interface import (
        DiffChunkerInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.request_deadline_interface import (
        RequestDeadlineInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.request_log_interface import (
        RequestLogInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.review_transport_interface import (
        ReviewTransportInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.sized_chat_interface import SizedChatInterface
    from vibey.infrastructure.gh.services.interfaces.slot_wait_interface import SlotWaitInterface
    from vibey.infrastructure.gh.services.interfaces.source_context_interface import (
        SourceContextInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.whole_review_interface import (
        WholeReviewInterface,
    )


@runtime_checkable
class LocalReviewInterface(Protocol):
    @staticmethod
    def build_prompt(diff: str, max_chars: int) -> str:
        """The diff half's prompt: the whole diff, or `ReviewRefused`. Never a cut one."""
        ...

    @classmethod
    def source_context(cls) -> SourceContextInterface: ...

    @classmethod
    def whole_review(cls) -> WholeReviewInterface: ...

    @classmethod
    def sized_chat(cls) -> SizedChatInterface: ...

    @staticmethod
    def review_payload(
        model: str,
        diff: str,
        max_chars: int,
        *,
        whole: WholeReviewInterface | None = ...,
        documents: Mapping[str, str] | None = ...,
        cut: Sequence[str] = ...,
        dropped: Sequence[str] = ...,
        think: str = ...,
        part: tuple[int, int] | None = ...,
        sources: Mapping[str, str] | None = ...,
        sources_cut: Sequence[str] = ...,
        sources_dropped: Sequence[str] = ...,
    ) -> dict[str, Any]:
        """The one review request, built but not sent: what `call_ollama` sends, and what a chunked review sizes its parts against, so the two cannot disagree about a request."""
        ...

    @staticmethod
    def call_ollama(
        base_url: str,
        model: str,
        diff: str,
        max_chars: int,
        timeout: int,
        *,
        sizer: ContextSizerInterface | None = ...,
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
        opener: Callable[..., Any] | None = ...,
        transport: ReviewTransportInterface | None = ...,
    ) -> dict[str, Any]:
        """One review request. `sizer` sizes it and says whether it fits; the default is `vibey.infrastructure.gh.services.fit_support`'s `ContextSizer`, the same rule the triage call uses. `whole` asks the whole review instead of the diff half, judged against `documents` (already trimmed to fit; `cut` and `dropped` name the ones that were cut short or left out). `think` is Ollama's reasoning effort, sent only when set; `part` marks one part of a chunked review; `sources` are the reference files, trimmed and named as `review_payload` says. `deadline` scales the request's timeout with its size (`timeout` without one), and `slot` waits for the model to come free before it is sent (`SizedChat.ask`); `log` records the request and how it ended, changing nothing it decides. Raises `ReviewRefused` for a diff past `max_chars` on the diff half, a request that does not fit, or a reply that is not a whole answer to all of it."""
        ...

    @classmethod
    def retried_errors(cls) -> tuple[type[BaseException], ...]: ...

    @classmethod
    def added_hunk_splitter(cls) -> AddedHunkSplitterInterface: ...

    @classmethod
    def diff_chunker(cls) -> DiffChunkerInterface: ...

    @staticmethod
    def review(
        argv: list[str] | None = ...,
        *,
        environ: Mapping[str, str] | None = ...,
        clock: Callable[[], float] | None = ...,
        opener: Callable[..., Any] | None = ...,
        slot_wait: Callable[..., SlotWaitInterface] | None = ...,
        sleep: Callable[[float], None] | None = ...,
        stdin: TextIO | None = ...,
    ) -> int:
        """Entry point for `vibey-gh local-review`."""
        ...

    @staticmethod
    def build_triage_prompt(issue_text: str, max_chars: int) -> str: ...

    @staticmethod
    def triage_payload(
        model: str, issue_text: str, max_chars: int, *, think: str = ...
    ) -> dict[str, Any]:
        """The one triage request, built but not sent."""
        ...

    @staticmethod
    def call_ollama_triage(
        base_url: str,
        model: str,
        issue_text: str,
        max_chars: int,
        timeout: int,
        *,
        sizer: ContextSizerInterface | None = ...,
        think: str = ...,
        opener: Callable[..., Any] | None = ...,
        transport: ReviewTransportInterface | None = ...,
    ) -> dict[str, Any]:
        """One triage request, sized, sent and read exactly as `call_ollama`'s is."""
        ...

    @staticmethod
    def triage(
        argv: list[str] | None = ...,
        *,
        opener: Callable[..., Any] | None = ...,
        stdin: TextIO | None = ...,
    ) -> int:
        """Entry point for `vibey-gh local-triage`."""
        ...
