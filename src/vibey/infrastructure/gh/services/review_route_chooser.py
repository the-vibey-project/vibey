# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from vibey.infrastructure.gh.models.review_refused import ReviewRefused
from vibey.infrastructure.gh.services.interfaces.loop_review_transport_interface import (
    LoopReviewTransportInterface,
)
from vibey.infrastructure.gh.services.interfaces.review_route_chooser_interface import (
    ReviewRouteChooserInterface,
)
from vibey.infrastructure.gh.services.interfaces.review_transport_interface import (
    ReviewTransportInterface,
)
from vibey.infrastructure.gh.services.loop_review_transport import LoopReviewTransport
from vibey.infrastructure.gh.services.ollama_review_transport import OllamaReviewTransport
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome


class ReviewRouteChooser(ReviewRouteChooserInterface):
    """Sovereignloop when a broker is configured and something on it can answer; otherwise
    Ollama directly, and the label says which and why (sub-doctrines 8.c, 10.f).

    The loop is never selected when nothing can answer it: `auto` then goes direct and says
    so, and a declared `loop` refuses, never quietly going direct."""

    BROKER_URL_ENV = "VIBEY_BUS_AMQP_URL"
    VIA_LOOP = "via sovereignloop"
    DECLARED_DIRECT = "direct Ollama: route = direct"
    NO_BROKER = "direct Ollama: no broker configured"
    NOT_ANSWERING = "direct Ollama: sovereignloop cannot answer"

    def __init__(
        self,
        *,
        environ: Mapping[str, str] | None = None,
        direct: Callable[[str, Callable[..., Any] | None], ReviewTransportInterface] | None = None,
        loop: Callable[[Sequence[str]], LoopReviewTransportInterface] | None = None,
    ) -> None:
        self._environ = os.environ if environ is None else environ
        self._direct = direct or (lambda url, opener: OllamaReviewTransport(url, opener=opener))
        self._loop = loop or (lambda command: LoopReviewTransport(command=command))

    def choose(
        self,
        *,
        route: str,
        loop_command: Sequence[str],
        base_url: str,
        model: str,
        opener: Callable[..., Any] | None = None,
    ) -> tuple[ReviewTransportInterface, str]:
        if route == "direct":
            return self._direct(base_url, opener), self.DECLARED_DIRECT
        if route != "loop" and not self._environ.get(self.BROKER_URL_ENV, "").strip():
            return self._direct(base_url, opener), self.NO_BROKER
        transport = self._loop(loop_command)
        reason = transport.unavailable_reason(model)
        if reason is None:
            return transport, self.VIA_LOOP
        if route == "loop":
            raise ReviewRefused(
                f"pr_automation.fallback.route is loop and sovereignloop cannot answer: {reason}",
                code=ReviewOutcome.MODEL_UNREACHABLE,
            )
        print(f"sovereignloop cannot answer, going direct: {reason}", file=sys.stderr)
        return self._direct(base_url, opener), self.NOT_ANSWERING
