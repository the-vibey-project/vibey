# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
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
class SizedChatInterface(Protocol):
    """One chat request sized so the model reads all of it, and a reply read honestly."""

    code_bytes: int

    def seal(self, payload: Mapping[str, Any], head: str, tail: str) -> dict[str, Any]:
        """A copy of `payload` that asks the runner to refuse rather than cut an oversized
        prompt, and that carries check code `head` at the start of the system prompt and
        `tail` at the end of the user prompt, with a schema field to echo both in."""

    def size(self, payload: Mapping[str, Any]) -> int:
        """Every character `ask` would send for `payload`, sealed with check codes of the
        length it writes: what a caller sizes a request by before it sends one."""
        ...

    def ask(
        self,
        base_url: str,
        payload: dict[str, Any],
        *,
        sizer: ContextSizerInterface,
        timeout: int,
        what: str,
        shown_chars: int,
        deadline: RequestDeadlineInterface | None = ...,
        slot: SlotWaitInterface | None = ...,
        log: RequestLogInterface | None = ...,
        opener: Callable[..., Any] | None = ...,
    ) -> dict[str, Any]:
        """Size `payload` from everything it sends, refuse it (`ReviewRefused`) when it
        does not fit the window beside the reserve, send it, and return `answer`'s reading
        of the reply. `what` names the part the caller cannot shrink -- "diff", "issue" --
        and `shown_chars` its length, for the refusal. A server's refusal (an HTTP error,
        such as the 400 for a prompt over the window) is a `ReviewRefused` carrying its
        message, never "unreachable".

        The model may write at most the sizer's reserve (`num_predict`). The request is sent
        with `deadline`'s seconds for its size, or `timeout` without one; with `slot`, only
        once the model has come free, and a request that started on a free slot and still
        ran past its deadline is a `ReviewRefused` coded `model_timeout` -- slow on this
        input, which a retry would not change -- rather than a transport failure.

        With `log`, the call is one attempt there, and the request is one `request` entry:
        what it sent, its deadline and how that was derived, how long it took, its outcome
        as a `code`, and Ollama's counters when the model answered. Recording it changes
        nothing the call decides, raises or returns."""

    @staticmethod
    def code(error: BaseException) -> str:
        """Why a request gave no verdict, in `vibey.infrastructure.gh.services.review_outcome`'s closed vocabulary:
        a refusal's own code, a transport failure's, `answer_unusable` for an answer that is
        not a verdict at all, else `unknown`."""
        ...

    def answer(
        self, body: Mapping[str, Any], *, num_ctx: int, reserve: int, codes: Sequence[str]
    ) -> dict[str, Any]:
        """The verdict in a reply, without its check-code field, or `ReviewRefused` naming
        why there is none: no count of what was read, a count past what the request was
        sized for, `done_reason` other than `stop`, reasoning with no answer, an answer that
        is not JSON, or one that does not echo every one of `codes`."""
