# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts of `domain/backend.py`: which endpoint a run talks to, how that
endpoint is identified in run meta, and what the gateway is handed at runtime."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class BackendIdentityInterface(Protocol):
    """Where a run's transcript lives. Compared, never inspected, by resume."""

    kind: str

    url: str

    @property
    def is_local(self) -> bool: ...

    def check_model(self, model: str) -> None: ...

    def check_server_tools(self) -> None: ...

    def resume_refusal(self, previous: BackendIdentityInterface | None) -> str | None:
        """Why this backend must not resume a session last run on ``previous``."""
        ...
