# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from vibey.infrastructure.gh.models.review_answer import ReviewAnswer
from vibey.infrastructure.gh.services.interfaces.context_sizer_interface import (
    ContextSizerInterface,
)
from vibey.infrastructure.gh.services.interfaces.ollama_review_transport_interface import (
    OllamaReviewTransportInterface,
)
from vibey.infrastructure.gh.services.interfaces.request_deadline_interface import (
    RequestDeadlineInterface,
)
from vibey.infrastructure.gh.services.interfaces.request_log_interface import RequestLogInterface
from vibey.infrastructure.gh.services.interfaces.sized_chat_interface import SizedChatInterface
from vibey.infrastructure.gh.services.interfaces.slot_wait_interface import SlotWaitInterface


class OllamaReviewTransport(OllamaReviewTransportInterface):
    """Asks Ollama directly. Every guard is `SizedChat`'s; this only names the route."""

    ROUTE = "direct-ollama"

    def __init__(
        self,
        base_url: str,
        *,
        chat: SizedChatInterface | None = None,
        opener: Callable[..., Any] | None = None,
    ) -> None:
        self._base_url = base_url
        self._chat = chat
        self._opener = opener

    @property
    def route(self) -> str:
        return self.ROUTE

    def chat(self) -> SizedChatInterface:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        return self._chat or LocalReview.sized_chat()

    def ask(
        self,
        payload: dict[str, Any],
        *,
        sizer: ContextSizerInterface,
        timeout: int,
        what: str,
        shown_chars: int,
        deadline: RequestDeadlineInterface | None = None,
        slot: SlotWaitInterface | None = None,
        log: RequestLogInterface | None = None,
    ) -> ReviewAnswer:
        verdict = self.chat().ask(
            self._base_url,
            payload,
            sizer=sizer,
            timeout=timeout,
            what=what,
            shown_chars=shown_chars,
            deadline=deadline,
            slot=slot,
            log=log,
            opener=self._opener,
        )
        where = f"direct Ollama at {self._base_url.rstrip('/')}"
        return ReviewAnswer(verdict, self.ROUTE, where)
