# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.run_request import RunRequest


@runtime_checkable
class LoopRunWebInterface(Protocol):
    """What a run request says about the web, turned into the session's variables."""

    def reason_to_reject(self, request: RunRequest) -> str | None:
        """Why the request's web reference is refused, or None."""
        ...

    def environment(self, request: RunRequest) -> dict[str, str]:
        """The session's web variables, built from this service's own hub."""
        ...
