# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class WireLogInterface(Protocol):
    """Records the lowest-level exchange with the model for an operator to follow live.

    One `call` is one `ask`; `attempt` counts the requests it needed (the budget retry
    and the empty-message retry are further attempts of the same call)."""

    def request(self, call: str, attempt: int, url: str, payload: Mapping[str, object]) -> None: ...

    def chunk(self, call: str, attempt: int, *, content: str, thinking: str) -> None:
        """A streamed fragment of the answer (`content`) and/or of the reasoning
        (`thinking`), as it arrived."""
        ...

    def response(
        self, call: str, attempt: int, body: Mapping[str, object], elapsed_seconds: float
    ) -> None: ...

    def error(
        self, call: str, attempt: int, error: BaseException, elapsed_seconds: float
    ) -> None: ...
