# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RunnerConfigInterface(Protocol):
    max_turns: int | None

    max_dollars: float | None

    model: str | None

    effort: str | None

    profile: str | None

    backend: object

    def aliases(self) -> object: ...

    def resolved_profile(self) -> object: ...

    def effective_log_chatter(self) -> str: ...

    def effective_partial_messages(self) -> bool: ...
